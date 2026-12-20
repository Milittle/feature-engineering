"""教学实验。复用 feval 的 CTR mock 和双代理，不执行准入判定。"""

from __future__ import annotations

import numpy as np
import polars as pl
from sklearn.metrics import log_loss, roc_auc_score

from feval import l2
from feval.mock import BASE, make_ctr_mock
from feval.spec import TargetSpec


def encode(df: pl.DataFrame) -> pl.DataFrame:
    """固定桶边避免在验证集上选切点。低基数整数在现有 LR 代理中走 one-hot。"""
    x = pl.col("c_ushape")
    return df.with_columns(
        shape_bin=(x.abs() >= 1.0).cast(pl.Int8) + (x.abs() >= 2.0).cast(pl.Int8),
        shape_sq=x * x,
    )


def compare(y, base, score):
    """固定容量选择最高分的 10% 记录，平分按行序。仅描述已曝光样本。"""
    k = max(1, len(y) // 10)
    old = np.argsort(-base, kind="stable")[:k]
    new = np.argsort(-score, kind="stable")[:k]
    return {
        "ll_gain": log_loss(y, base) - log_loss(y, score),
        "auc_gain": roc_auc_score(y, score) - roc_auc_score(y, base),
        "pcoc": score.sum() / y.sum() if y.sum() else np.nan,
        "replaced": 1 - np.intersect1d(old, new).size / k,
        "ctr_pp": 100 * (y[new].mean() - y[old].mean()),
    }


def run():
    spec = TargetSpec("CTR", primary_metric="logloss")
    train, valid = l2.time_split(encode(make_ctr_mock(seed=7, n_probes=0)), spec)
    y = valid[spec.label].to_numpy()
    print(f"CTR mock | train={train.height} valid={len(y)} | day={valid[spec.day_key].min()}")
    print("模型  表达          ΔLogLoss     ΔAUC       PCOC    换入率    ΔCTR(pp)")
    for name, predict in (("LR", l2.lr_scores), ("LGB", l2.lgb_scores)):
        base = predict(train, valid, BASE, spec.label)
        for col in ("base", "shrink", "c_ushape", "shape_bin", "shape_sq", "c_noise"):
            if col == "base":
                pred = base
            elif col == "shrink":
                pred = base * 0.8  # 严格单调缩放，只改变概率尺度
            else:
                pred = predict(train, valid, BASE + [col], spec.label)
            m = compare(y, base, pred)
            print(f"{name:<4} {col:<12} {m['ll_gain']:+.6f}  {m['auc_gain']:+.6f}  "
                  f"{m['pcoc']:.4f}  {m['replaced']:7.2%}  {m['ctr_pp']:+.3f}")


if __name__ == "__main__":
    run()
