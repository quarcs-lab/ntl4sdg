"""The spatial models: the multiscale wrapper, and the place and one-slope models.

`code/spatial.py` adds four things on top of mgwr, and each is checked here on
small synthetic surfaces. The slope is converted back to original units, a
local slope is significant only above the corrected critical value, and a
bandwidth on the search floor or ceiling is reported rather than hidden. The
place model and the model with one slope (D-0033) are proven against mgwr's
own kernel and GWR, against ordinary least squares in the limit, and against a
planted slope.
"""
from __future__ import annotations

import numpy as np
import pytest
from scipy import stats

import config as C
import estimators as E
import spatial as S


@pytest.fixture(scope="module")
def fit():
    rng = np.random.default_rng(11)
    n = 150
    coords = rng.uniform(0, 100_000, size=(n, 2))
    x = rng.normal(2.0, 3.0, n)                      # deliberately not unit scale
    b = 4.0 * (coords[:, 0] / 100_000) - 2.0        # -2 in the west, +2 in the east
    y = 50.0 + b * x + rng.normal(0, 1.0, n)
    return S.fit_mgwr(coords, y, x), y, x, b


def test_slope_is_back_transformed_to_original_units(fit):
    f, y, x, _ = fit
    np.testing.assert_allclose(f.b1, f.params_std[:, 1] * y.std() / x.std(), rtol=1e-12)


def test_recovers_the_sign_of_a_planted_surface(fit):
    f, _, _, b = fit
    assert np.corrcoef(f.b1, b)[0, 1] > 0.9
    strong = np.abs(b) > 1.0
    assert (np.sign(f.b1[strong]) == np.sign(b[strong])).mean() > 0.95


def test_significance_uses_the_corrected_critical_value(fit):
    f, _, _, _ = fit
    crit = stats.t.ppf(1 - (C.SIG_ALPHA / f.enp[1]) / 2, f.n - 1)
    assert f.crit_corrected[1] == pytest.approx(crit)
    np.testing.assert_array_equal(f.sig, np.abs(f.tvalues[:, 1]) > crit)
    assert f.crit_corrected[1] > f.crit_uncorrected
    # Correcting can only remove significance, never add it.
    assert not (f.sig & ~f.sig_unc).any()


def test_floor_detection():
    f = S.MgwrFit.__new__(S.MgwrFit)
    f.bw, f.bw_min = np.array([10.0, 50.0]), 10.0
    assert f.at_floor() == [0]
    f.bw = np.array([11.0, 50.0])
    assert f.at_floor() == []


def test_package_default_floor():
    assert S.search_floor(None) == 44.0
    assert S.search_floor(C.MGWR_BW_MIN) == float(C.MGWR_BW_MIN)


def test_local_r2_reproduces_mgwr_for_a_single_bandwidth():
    """The local R2 of Figure 3 is mgwr's own formula, proven on a plain GWR.

    mgwr offers GWRResults.localR2 only for one bandwidth. Applied to a GWR
    fit at its own bandwidth, `local_r2` must return the library's numbers,
    so the only new choice for the multiscale model is which bandwidth's
    kernel to use (D-0032).
    """
    from mgwr.gwr import GWR
    from mgwr.sel_bw import Sel_BW
    rng = np.random.default_rng(5)
    n = 120
    coords = rng.uniform(0, 100_000, size=(n, 2))
    x = rng.normal(size=(n, 1))
    y = (1.0 + coords[:, :1] / 100_000) * x + rng.normal(0, 0.5, (n, 1))
    bw = Sel_BW(coords, y, x, kernel="bisquare", fixed=False).search()
    res = GWR(coords, y, x, bw, kernel="bisquare", fixed=False).fit()
    np.testing.assert_allclose(S.local_r2(coords, y, res.predy, bw),
                               res.localR2.ravel(), rtol=0, atol=1e-12)


def test_local_r2_is_at_most_one_and_finite(fit):
    f, _, _, _ = fit
    assert f.local_r2.shape == (f.n,)
    assert np.isfinite(f.local_r2).all()
    assert (f.local_r2 <= 1.0).all()


def test_ceiling_detection():
    f = S.MgwrFit.__new__(S.MgwrFit)
    f.bw, f.n = np.array([31.0, 342.0]), 343
    assert f.at_ceiling() == [1]
    f.bw = np.array([31.0, 341.0])
    assert f.at_ceiling() == []


# --------------------------------------------------------------------------- #
# Place alone, and place and light with one slope (D-0033)
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def world():
    """A smooth local level, one global slope of 1.5, noise."""
    rng = np.random.default_rng(17)
    n = 140
    coords = rng.uniform(0, 300_000, size=(n, 2))
    level = 3.0 * np.sin(coords[:, 0] / 60_000) + 2.0 * np.cos(coords[:, 1] / 80_000)
    x = rng.normal(0.0, 1.0, n) + 0.3 * level          # light correlated with place
    y = 10.0 + level + 1.5 * x + rng.normal(0, 0.5, n)
    return coords, y, x


def test_bisquare_weights_reproduce_mgwr_kernel(world):
    from mgwr.kernels import Kernel
    coords, _, _ = world
    d = S.distances(coords)
    for bw in (10, 37, len(coords)):
        w = S.bisquare_weights(d, bw)
        ref = np.array([Kernel(i, coords, bw, fixed=False, function="bisquare").kernel
                        for i in range(len(coords))])
        np.testing.assert_allclose(w, ref, rtol=0, atol=1e-12)


def test_place_alone_is_mgwr_gwr_on_a_constant(world):
    """The place model is a GWR on a constant alone: same fit, same AICc, and
    the exhaustive search finds the AICc minimum."""
    from mgwr.gwr import GWR
    coords, y, _ = world
    pl = S.fit_place(coords, y)
    ys = E.standardize(y).reshape(-1, 1)
    res = GWR(coords, ys, np.ones_like(ys), pl.bw, kernel="bisquare", fixed=False,
              constant=False).fit()
    np.testing.assert_allclose(pl.yhat, res.predy.ravel(), rtol=0, atol=1e-12)
    assert pl.aicc == pytest.approx(res.aicc, rel=1e-10)
    assert pl.r2 == pytest.approx(res.R2, rel=1e-10)
    assert pl.enp == pytest.approx(res.tr_S, rel=1e-10)
    for bw in (pl.bw - 1, pl.bw + 1):
        if C.MGWR_BW_MIN <= bw <= len(y):
            other = GWR(coords, ys, np.ones_like(ys), bw, kernel="bisquare", fixed=False,
                        constant=False).fit()
            assert other.aicc >= pl.aicc - 1e-9


def test_mixed_estimator_is_ols_with_a_global_mean_smoother(world):
    """With S = 11'/n the local intercept is one constant, so Speckman's
    estimator is the ordinary least squares slope and the trace is two."""
    _, y, x = world
    ys, xs = E.standardize(y), E.standardize(x)
    n = ys.size
    b, c, yhat, k = S.mixed_at(np.full((n, n), 1.0 / n), ys, xs)
    ols = E.ols_hc1(ys, xs)
    assert b == pytest.approx(ols.params[E.SLOPE], rel=1e-12)
    assert k == pytest.approx(2.0, rel=1e-12)
    np.testing.assert_allclose(yhat, ols.params[E.CONST] + ols.params[E.SLOPE] * xs,
                               rtol=0, atol=1e-12)


def test_mixed_hat_matrix_reproduces_the_fit(world):
    """yhat = H y with H = S + (I - S) x c', and tr H is the reported trace."""
    coords, y, x = world
    ys, xs = E.standardize(y), E.standardize(x)
    Sm = S.smoother(S.distances(coords), 25)
    b, c, yhat, k = S.mixed_at(Sm, ys, xs)
    H = Sm + np.outer(xs - Sm @ xs, c)
    np.testing.assert_allclose(H @ ys, yhat, rtol=0, atol=1e-12)
    assert np.trace(H) == pytest.approx(k, rel=1e-12)
    assert b == pytest.approx(c @ ys, rel=1e-12)


def test_mixed_recovers_a_planted_global_slope_that_ols_misses(world):
    """Light is correlated with place, so ordinary least squares is biased and
    the model with a local intercept recovers the planted slope of 1.5."""
    coords, y, x = world
    mx = S.fit_mixed(coords, y, x)
    assert mx.b == pytest.approx(1.5, abs=0.15)
    assert abs(E.ols_hc1(y, x).params[E.SLOPE] - 1.5) > abs(mx.b - 1.5)
    lo, hi = mx.ci
    assert lo < mx.b < hi
    assert set(mx.se) == {"hc", *C.CONLEY_CUTOFFS_KM}
    assert all(v > 0 for v in mx.se.values())


def test_knn_weights_match_libpysal(world):
    from libpysal.weights import KNN
    coords, _, _ = world
    w = S.knn_weights(coords, k=C.MORAN_K)
    ref = KNN.from_array(coords, k=C.MORAN_K)
    for i in range(len(coords)):
        assert set(np.flatnonzero(w[i])) == set(ref.neighbors[i])
    np.testing.assert_allclose(w.sum(axis=1), 1.0)


def test_moran_detects_a_smooth_surface_and_not_noise(world):
    coords, _, _ = world
    smooth = coords[:, 0] / 1000.0
    i_s, p_s = S.moran_i(smooth, coords)
    assert i_s > 0.5 and p_s == pytest.approx(1.0 / (C.MORAN_PERMUTATIONS + 1))
    noise = np.random.default_rng(4).normal(size=len(coords))
    i_n, p_n = S.moran_i(noise, coords)
    assert abs(i_n) < 0.1 and p_n > 0.05
    # The statistic is the textbook formula on row-standardized weights.
    z = noise - noise.mean()
    w = S.knn_weights(coords)
    assert i_n == pytest.approx(len(z) / w.sum() * (z @ w @ z) / (z @ z), rel=1e-12)


@pytest.fixture(scope="module")
def surface():
    rng = np.random.default_rng(23)
    n = 120
    coords = rng.uniform(0, 100_000, size=(n, 2))
    place = np.sin(coords[:, 0] / 20_000) + np.cos(coords[:, 1] / 25_000)
    x = place + rng.normal(0, 1.0, n)                 # light shares the place pattern
    y = 3.0 * place + 1.5 * x + rng.normal(0, 0.5, n)
    return coords, y, x


def test_place_left_out_fit_is_the_mean_of_the_other_municipalities(surface):
    """The left-out R2 of the place model (D-0040) predicts each point from
    its neighbours alone: the kernel mean with its own weight removed."""
    coords, y, _ = surface
    pl = S.fit_place(coords, y)
    ys = E.standardize(y)
    W = S.bisquare_weights(S.distances(coords), pl.bw)
    np.fill_diagonal(W, 0.0)
    others = (W @ ys) / W.sum(1)
    assert pl.loo_r2 == pytest.approx(1 - np.sum((ys - others) ** 2) / np.sum((ys - ys.mean()) ** 2),
                                      rel=1e-10)
    assert pl.loo_r2 < pl.r2 and 0 < pl.self_weight < 1


def test_one_slope_against_light_alone(surface):
    """The difference from the least squares slope is the difference of the
    two estimates, and the slope between neighbourhoods is the least squares
    slope of the local means (D-0040)."""
    coords, y, x = surface
    mx = S.fit_mixed(coords, y, x)
    ols = E.ols_hc1(y, x)
    assert mx.diff == pytest.approx(mx.b - ols.params[E.SLOPE], rel=1e-10)
    assert mx.se_diff > 0 and 0 <= mx.p_diff <= 1
    Sm = S.smoother(S.distances(coords), mx.bw)
    between = E.ols_hc1(Sm @ y, Sm @ x).params[E.SLOPE]
    assert mx.b_between == pytest.approx(between, rel=1e-10)
    assert 0 < mx.share_within < 1
    # Place is planted to raise both y and x, so the slope within
    # neighbourhoods is the flatter one here and recovers the planted 1.5.
    assert abs(mx.b - 1.5) < 0.3 and mx.b_between > mx.b
    assert mx.loo_r2 < mx.r2
