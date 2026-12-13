"""Ordinary least squares with HC1 and Conley standard errors, written out in numpy.

Every global slope in the paper (Figure 1, Table B.1, the robustness appendix)
comes from `ols_hc1` or `ols_conley` below. They share one estimate and differ
only in the covariance: HC1 allows each residual its own variance, and Conley
(1999) also lets the residuals of nearby municipalities covary (D-0033).

Both are written out rather than imported so that a reader can see the
algebra, and so that `scripts/audit/rederive_03.py` can refit every cell with
statsmodels as a genuinely independent implementation. An audit that reused
these functions would prove nothing.

The returned `Fit` exposes `.params`, `.bse`, `.pvalues` (pandas Series indexed
by term name) and `.nobs`, which is the interface `code/latexout.py` consumes,
so a statsmodels result and a `Fit` are interchangeable in every emitter.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

CONST = "const"
SLOPE = "x"


@dataclass
class Fit:
    params: pd.Series
    bse: pd.Series
    pvalues: pd.Series
    nobs: int
    r2: float
    rss: float
    cov: np.ndarray = field(repr=False)
    df_resid: int = 0

    @property
    def tvalues(self) -> pd.Series:
        return self.params / self.bse


def ols_hc1(y, x) -> Fit:
    """Regress y on a constant and one regressor; HC1 robust covariance (A5: unweighted).

    HC1 is the White sandwich scaled by n / (n - k), the small-sample version
    Stata reports as `robust`. With k = 2 parameters and n = 343 the scaling
    is under one percent, so the choice matters for honesty, not for results.
    """
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    n = y.size
    X = np.column_stack([np.ones(n), x])
    k = X.shape[1]

    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    e = y - X @ beta
    meat = (X * e[:, None] ** 2).T @ X
    cov = xtx_inv @ meat @ xtx_inv * n / (n - k)
    se = np.sqrt(np.diag(cov))

    df = n - k
    t = beta / se
    p = 2.0 * stats.t.sf(np.abs(t), df)
    rss = float(e @ e)
    tss = float(((y - y.mean()) ** 2).sum())

    names = [CONST, SLOPE]
    return Fit(params=pd.Series(beta, index=names),
               bse=pd.Series(se, index=names),
               pvalues=pd.Series(p, index=names),
               nobs=int(n), r2=1.0 - rss / tss, rss=rss, cov=cov, df_resid=df)


def bartlett_weights(coords, cutoff_km: float) -> np.ndarray:
    """The n x n Bartlett weights of Conley (1999) on projected coordinates.

    w_ij = 1 - d_ij / cutoff for d_ij < cutoff and 0 beyond, with d_ij the
    Euclidean distance in kilometres between two points given in metres. The
    diagonal is one, so with a cutoff below the smallest distance the weights
    are the identity and the Conley covariance is the HC1 covariance.
    """
    c = np.asarray(coords, dtype=float)
    d = np.sqrt(((c[:, None, :] - c[None, :, :]) ** 2).sum(-1)) / 1000.0
    return np.clip(1.0 - d / float(cutoff_km), 0.0, None)


def ols_conley(y, x, coords, cutoff_km: float) -> Fit:
    """Regress y on a constant and one regressor; Conley (1999) covariance.

    The meat sums the outer products of the scores x_i e_i over every pair of
    municipalities, weighted by `bartlett_weights`; the scaling n / (n - k) is
    the one HC1 uses, so the two errors differ only through the spatial
    weights. The estimate, R2 and residuals are those of `ols_hc1`.
    """
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    n = y.size
    X = np.column_stack([np.ones(n), x])
    k = X.shape[1]

    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    e = y - X @ beta
    scores = X * e[:, None]
    meat = scores.T @ bartlett_weights(coords, cutoff_km) @ scores
    cov = xtx_inv @ meat @ xtx_inv * n / (n - k)
    var = np.diag(cov)
    if (var <= 0).any():
        raise RuntimeError("the Conley covariance is not positive on its diagonal; "
                           "the Bartlett weights are not positive definite here")
    se = np.sqrt(var)

    df = n - k
    p = 2.0 * stats.t.sf(np.abs(beta / se), df)
    rss = float(e @ e)
    tss = float(((y - y.mean()) ** 2).sum())
    names = [CONST, SLOPE]
    return Fit(params=pd.Series(beta, index=names),
               bse=pd.Series(se, index=names),
               pvalues=pd.Series(p, index=names),
               nobs=int(n), r2=1.0 - rss / tss, rss=rss, cov=cov, df_resid=df)


def confidence_band(fit: Fit, grid, level: float = 0.95):
    """Pointwise confidence band for the fitted mean a + b x over `grid`.

    Uses the covariance of `fit` itself, so the band in Figure 1 and the
    standard error reported for the same fit can never disagree.
    """
    g = np.asarray(grid, dtype=float)
    G = np.column_stack([np.ones_like(g), g])
    yhat = G @ fit.params.to_numpy()
    se = np.sqrt(np.einsum("ij,jk,ik->i", G, fit.cov, G))
    crit = stats.t.ppf(0.5 + level / 2.0, fit.df_resid)
    return yhat, yhat - crit * se, yhat + crit * se


def gaussian_aicc(rss: float, n: int, k: float) -> float:
    """Corrected Akaike criterion for a Gaussian model with k effective parameters.

    This is equation 2.33 of Fotheringham, Brunsdon and Charlton (2002), the
    formula the mgwr package uses for its own AICc, so the ordinary least
    squares value in Table B.1 is comparable with the values of the spatial
    models beside it when all are computed on the same standardized
    variables. For ordinary least squares k is the number of coefficients; for
    a spatial model it is the trace of the hat matrix.
    """
    return float(n * np.log(rss / n) + n * np.log(2.0 * np.pi)
                 + n * (n + k) / (n - k - 2.0))


def loo_r2(y, yhat, leverage) -> float:
    """R2 with each observation left out of its own fit (D-0040).

    For any linear smoother yhat = H y, the residual of i when i is left out
    of the fit is e_i / (1 - h_ii), with h_ii the diagonal of H. So this is
    1 - PRESS / TSS, the cross-validated R2, computed exactly with no refit.
    It does not let a model fit a municipality with that municipality's own
    value, which an in-sample R2 rewards, and a local smoother does most.
    """
    y = np.asarray(y, dtype=float).ravel()
    e = (y - np.asarray(yhat, dtype=float).ravel()) / (1.0 - np.asarray(leverage, dtype=float).ravel())
    return float(1.0 - (e @ e) / np.sum((y - y.mean()) ** 2))


def ols_loo_r2(y, x) -> float:
    """The leave-one-out R2 of the regression of y on a constant and x."""
    y = np.asarray(y, dtype=float)
    X = np.column_stack([np.ones(y.size), np.asarray(x, dtype=float)])
    H = X @ np.linalg.inv(X.T @ X) @ X.T
    return loo_r2(y, H @ y, np.diag(H))


def ols_slope_weights(x) -> np.ndarray:
    """The vector a with a'y the least squares slope of y on a constant and x."""
    x = np.asarray(x, dtype=float)
    d = x - x.mean()
    return d / float(d @ d)


def standardize(v):
    """Mean zero, standard deviation one (population SD, as mgwr examples use)."""
    v = np.asarray(v, dtype=float)
    return (v - v.mean()) / v.std()
