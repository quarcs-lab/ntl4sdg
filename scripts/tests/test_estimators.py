"""The ordinary least squares estimator against closed forms and statsmodels.

`code/estimators.py` writes the estimator out in numpy so a reader can see it.
That is only a virtue if it is right, so every quantity it reports is checked
here against a second implementation that shares no code with it.
"""
from __future__ import annotations

import numpy as np
import pytest
import statsmodels.api as sm

import estimators as E


@pytest.fixture(scope="module")
def data():
    rng = np.random.default_rng(7)
    n = 200
    x = rng.normal(size=n)
    # Heteroskedastic on purpose, so HC1 and the classical SE differ.
    y = 1.5 + 0.8 * x + rng.normal(size=n) * (0.5 + np.abs(x))
    return y, x


def test_coefficients_and_hc1_match_statsmodels(data):
    y, x = data
    ours = E.ols_hc1(y, x)
    ref = sm.OLS(y, sm.add_constant(x)).fit(cov_type="HC1")
    np.testing.assert_allclose(ours.params.to_numpy(), ref.params, rtol=1e-12)
    np.testing.assert_allclose(ours.bse.to_numpy(), ref.bse, rtol=1e-10)
    np.testing.assert_allclose(ours.r2, ref.rsquared, rtol=1e-12)


def test_p_values_use_a_t_distribution_with_n_minus_two_df(data):
    y, x = data
    ours = E.ols_hc1(y, x)
    ref = sm.OLS(y, sm.add_constant(x)).fit(cov_type="HC1", use_t=True)
    np.testing.assert_allclose(ours.pvalues.to_numpy(), ref.pvalues, rtol=1e-8)
    assert ours.df_resid == len(y) - 2


def test_recovers_a_planted_slope():
    rng = np.random.default_rng(1)
    x = rng.normal(size=5000)
    y = 2.0 - 0.5 * x + rng.normal(scale=0.1, size=5000)
    fit = E.ols_hc1(y, x)
    assert fit.params[E.SLOPE] == pytest.approx(-0.5, abs=0.01)
    assert fit.params[E.CONST] == pytest.approx(2.0, abs=0.01)


def test_band_uses_the_same_covariance_as_the_slope(data):
    """At x = 0 the band half-width is t * SE(intercept); far out it widens."""
    y, x = data
    fit = E.ols_hc1(y, x)
    yhat, lo, hi = E.confidence_band(fit, [0.0, 5.0])
    from scipy import stats
    crit = stats.t.ppf(0.975, fit.df_resid)
    assert hi[0] - yhat[0] == pytest.approx(crit * fit.bse[E.CONST], rel=1e-10)
    assert (hi[1] - lo[1]) > (hi[0] - lo[0])
    assert yhat[0] == pytest.approx(fit.params[E.CONST])


def test_gaussian_aicc_matches_the_loglikelihood_form():
    """mgwr writes AICc as -2 llf + 2n(k+1)/(n-k-2); ours must be the same number."""
    rng = np.random.default_rng(3)
    n, k = 120, 2
    e = rng.normal(size=n)
    rss = float(e @ e)
    llf = -n / 2.0 * (np.log(2 * np.pi) + np.log(rss / n) + 1.0)
    expected = -2.0 * llf + 2.0 * n * (k + 1.0) / (n - k - 2.0)
    assert E.gaussian_aicc(rss, n, k) == pytest.approx(expected, rel=1e-12)


def test_standardize():
    v = E.standardize([1.0, 2.0, 3.0, 4.0])
    assert v.mean() == pytest.approx(0.0, abs=1e-15)
    assert v.std() == pytest.approx(1.0)


# --------------------------------------------------------------------------- #
# Conley (1999) errors (D-0033)
# --------------------------------------------------------------------------- #
def test_conley_equals_hc1_when_no_two_points_are_within_the_cutoff(data):
    """With a cutoff below the smallest distance the Bartlett weights are the
    identity, so the Conley covariance is the HC1 covariance exactly."""
    y, x = data
    rng = np.random.default_rng(2)
    coords = rng.uniform(0, 1_000_000, size=(len(y), 2))     # metres
    hc1, con = E.ols_hc1(y, x), E.ols_conley(y, x, coords, cutoff_km=1e-6)
    np.testing.assert_allclose(con.bse.to_numpy(), hc1.bse.to_numpy(), rtol=1e-12)
    np.testing.assert_allclose(con.params.to_numpy(), hc1.params.to_numpy(), rtol=1e-12)
    assert con.r2 == pytest.approx(hc1.r2)


def test_conley_equals_the_cluster_sum_on_coincident_clusters(data):
    """Points that share a location have Bartlett weight one and clusters far
    apart have weight zero, so the Conley meat is the cluster-robust meat;
    statsmodels scales it by G/(G-1) (n-1)/(n-k), ours by n/(n-k)."""
    y, x = data
    n, k = len(y), 2
    groups = np.arange(n) % 20
    coords = np.column_stack([groups * 1_000_000.0, np.zeros(n)])   # 1000 km apart
    con = E.ols_conley(y, x, coords, cutoff_km=100)
    ref = sm.OLS(y, sm.add_constant(x)).fit(cov_type="cluster", cov_kwds={"groups": groups})
    g = 20
    ours = con.cov / (n / (n - k))
    theirs = np.asarray(ref.cov_params()) / (g / (g - 1) * (n - 1) / (n - k))
    np.testing.assert_allclose(ours, theirs, rtol=1e-10)


def test_bartlett_weights_fall_linearly_to_zero_at_the_cutoff():
    coords = np.array([[0.0, 0.0], [50_000.0, 0.0], [100_000.0, 0.0], [250_000.0, 0.0]])
    w = E.bartlett_weights(coords, cutoff_km=100)
    np.testing.assert_allclose(np.diag(w), 1.0)
    assert w[0, 1] == pytest.approx(0.5)
    assert w[0, 2] == 0.0 and w[0, 3] == 0.0
    np.testing.assert_allclose(w, w.T)


def test_loo_r2_equals_refitting_without_each_observation(data):
    """The leave-one-out R2 (D-0040) is exactly what n refits would give."""
    y, x = data
    press = 0.0
    for i in range(len(y)):
        keep = np.arange(len(y)) != i
        m = E.ols_hc1(y[keep], x[keep])
        press += (y[i] - m.params[E.CONST] - m.params[E.SLOPE] * x[i]) ** 2
    assert E.ols_loo_r2(y, x) == pytest.approx(1 - press / np.sum((y - y.mean()) ** 2), rel=1e-10)
    assert E.ols_loo_r2(y, x) < E.ols_hc1(y, x).r2


def test_slope_weights_reproduce_the_least_squares_slope(data):
    y, x = data
    assert E.ols_slope_weights(x) @ y == pytest.approx(E.ols_hc1(y, x).params[E.SLOPE], rel=1e-12)
