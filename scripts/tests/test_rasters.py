"""The block reductions that prepare the light rasters for print (D-0038)."""
from __future__ import annotations

import numpy as np
import pytest

import config as C
import rasters as R


def grid(values) -> np.ndarray:
    k = C.RASTER_BLOCK
    return np.asarray(values, dtype="float32").reshape(k, k)


def test_pool_max_keeps_a_lone_lit_pixel():
    k = C.RASTER_BLOCK
    a = np.zeros((k, k), dtype="float32")
    a[-1, -1] = 3.5
    assert R.pool_max(a).item() == 3.5


def test_pool_max_ignores_pixels_outside_bolivia():
    k = C.RASTER_BLOCK
    a = np.full((k, k), np.nan, dtype="float32")
    a[0, 0] = 0.2
    assert R.pool_max(a).item() == np.float32(0.2)
    assert np.isnan(R.pool_max(np.full((k, k), np.nan, dtype="float32")).item())


def test_pool_extreme_keeps_the_largest_move_with_its_sign():
    k = C.RASTER_BLOCK
    a = np.zeros((k, k), dtype="float32")
    a[0, 0], a[-1, -1] = 1.0, -4.0
    assert R.pool_extreme(a).item() == -4.0
    a[0, 0] = 5.0
    assert R.pool_extreme(a).item() == 5.0


def test_the_stretch_reaches_from_its_floor_to_its_top():
    s = C.NTL_STRETCH
    assert 0 < s["floor"] < s["top"]
    assert s["breaks"][0] == s["floor"] and s["breaks"][-1] == s["top"]
    assert list(s["breaks"]) == sorted(set(s["breaks"]))


def test_epsilon_is_a_tenth_of_the_median_positive_pixel():
    a = np.array([0.0, 1.0, 3.0], dtype="float32")
    b = np.array([0.0, 2.0, 0.0], dtype="float32")
    assert R.epsilon(a, b) == pytest.approx(C.NTL_EPS_SHARE * 2.0)


def test_log_change_covers_exactly_the_pixels_lit_in_either_year():
    f = C.NTL_STRETCH["floor"]
    eps = 0.05
    initial = np.array([0.0, 0.0, 1.0, 1.0], dtype="float32")
    final = np.array([0.0, 2.0, 2.0, 0.0], dtype="float32")
    lp = R.log_change(initial, final, eps)
    assert np.isnan(lp[0])
    np.testing.assert_allclose(lp[1:], np.log((final[1:] + eps) / (initial[1:] + eps)),
                               rtol=1e-6)
    assert np.isnan(R.log_change(np.array([f / 2]), np.array([f / 2]), eps)).all()


def test_the_legend_prints_each_break_as_a_percent_change():
    labels = C.change_class_labels()
    assert len(labels) == len(C.NTL_CHANGE_BREAKS) + 1
    assert labels[-1] == "above +172%" and labels[0] == "below \u221263%"
