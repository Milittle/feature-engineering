import numpy as np
import polars as pl
import pytest

from labs.feature_value import compare, encode


def test_fixed_bins_and_squared_values():
    frame = encode(pl.DataFrame({"c_ushape": [-2., -1., 0., 0.99, 2.]}))
    assert frame["shape_bin"].to_list() == [2, 1, 0, 0, 2]
    assert frame["shape_sq"].to_list() == pytest.approx([4, 1, 0, 0.9801, 4])


def test_rescaling_changes_calibration_but_preserves_fixed_capacity_selection():
    p = np.linspace(0.05, 0.95, 20)
    y = np.tile([0, 1], 10)
    result = compare(y, p, p * 0.8)
    assert result["pcoc"] == pytest.approx(0.8)
    assert result["auc_gain"] == result["replaced"] == result["ctr_pp"] == 0


def test_top_decile_turnover_and_click_change():
    p = np.linspace(0.05, 0.95, 20)
    y = np.tile([0, 1], 10)
    alt = p.copy()
    alt[[17, 18]] = alt[[18, 17]]
    result = compare(y, p, alt)
    assert result["replaced"] == 0.5
    assert result["ctr_pp"] == 50
