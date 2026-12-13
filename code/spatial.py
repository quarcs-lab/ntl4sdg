"""The spatial models of section 4, the only place mgwr is called.

`fit_mgwr` implements M2 to M5 of PROPOSAL.md section 4 for one panel and
returns plain numpy and pandas objects, so nothing downstream needs to know the
mgwr result classes.

  M2  y_i = b0(u_i, v_i) + b1(u_i, v_i) x_i + e_i, a bandwidth per surface
  M3  y and x standardized before estimation; the slope is converted back to
      original units by b1 * sd(y) / sd(x), so it compares with the ordinary
      least squares slope of Figure 1
  M4  adaptive bisquare kernel, golden-section search on AICc, from the
      search floor config.MGWR_BW_MIN (see config.py for why)
  M5  a local slope is significant when |t| exceeds the critical value at the
      corrected level alpha / ENP_j of da Silva and Fotheringham (2016)

Two more models separate what place explains from what light adds (D-0033).
`fit_place` lets only the intercept vary: a kernel-weighted local mean of the
index, with no light. `fit_mixed` adds light with one slope for all of
Bolivia, the mixed geographically weighted regression of Fotheringham,
Brunsdon and Charlton (2002), estimated as in Speckman (1988):

  b = [x'(I - S)'(I - S) x]^-1 x'(I - S)'(I - S) y,   yhat = S y + b (I - S) x

with S the row-normalized bisquare smoother of the local intercept. Its hat
matrix is H = S + (I - S) x c', with c' the row vector that maps y to b, so its
trace is the effective number of parameters that enters the AICc. Both use the
kernel of mgwr (`bisquare_weights` reproduces mgwr.kernels.Kernel, which a
test asserts), and each bandwidth is the AICc minimum over every whole number
of neighbours from the search floor to n.

`local_r2` is the geographically weighted R2 of Fotheringham, Brunsdon and
Charlton (2002, eqs 9.8 to 9.10), the formula of mgwr's GWRResults.localR2.
Figure 3 maps the local R2 of the multiscale model minus that of the place
model, both on the kernel of the slope surface: what light adds to the fit
around each municipality beyond what place explains there.

The corrected critical value is what mgwr 2.2.1 applies when `filter_tvals` is
called WITHOUT an alpha. It is recomputed here from ENP_j as well, and the two
must agree, so a future mgwr that changes that default fails loudly instead of
silently changing which municipalities are white on the map.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from mgwr.gwr import MGWR
from mgwr.kernels import Kernel
from mgwr.sel_bw import Sel_BW
from scipy import stats

import config as C
import estimators as E

KERNEL_EPS = 1.0000001   # mgwr.kernels.Kernel widens the adaptive bandwidth by this


@dataclass
class MgwrFit:
    bw: np.ndarray            # selected neighbours, one per surface (b0, b1)
    params_std: np.ndarray    # n x 2, standardized units
    tvalues: np.ndarray       # n x 2
    enp: np.ndarray           # effective number of parameters per surface
    crit_corrected: np.ndarray    # critical |t| per surface, corrected level
    crit_uncorrected: float       # critical |t| at SIG_ALPHA, no correction
    b1: np.ndarray            # local slope, original units (M3)
    sig: np.ndarray           # bool, slope significant at the corrected level
    sig_unc: np.ndarray       # bool, slope significant at SIG_ALPHA uncorrected
    aicc: float
    r2: float
    resid: np.ndarray         # residuals, standardized units
    local_r2: np.ndarray      # local R2 on the kernel of the slope surface
    loo_r2: float             # R2 with each municipality left out of its own fit
    aicc_ols: float           # ordinary least squares, same standardized data
    r2_ols: float
    loo_r2_ols: float
    bw_min: float             # the floor the search started from
    n: int
    p_vary: np.ndarray | None = None   # Monte Carlo p-value per surface, baseline only

    def at_floor(self) -> list[int]:
        """Indices of surfaces whose selected bandwidth sits on the search floor."""
        return [j for j, b in enumerate(self.bw) if b <= self.bw_min]

    def at_ceiling(self) -> list[int]:
        """Indices of surfaces whose bandwidth reaches the search ceiling.

        The golden-section search runs up to n neighbours and settles within
        one of its bound, so n - 1 or more means the AICc kept falling as the
        surface widened: the data do not support a surface that varies, and
        the model with one slope is the one to read (D-0033).
        """
        return [j for j, b in enumerate(self.bw) if b >= self.n - 1]


@dataclass
class PlaceFit:
    """Place alone: the intercept varies over space, and there is no light."""
    bw: int
    yhat: np.ndarray          # standardized units
    resid: np.ndarray
    enp: float                # trace of the smoother
    aicc: float
    r2: float
    loo_r2: float             # R2 with each municipality left out of its own fit
    self_weight: float        # mean weight a municipality gets in its own fit
    n: int


@dataclass
class MixedFit:
    """Place and light with one slope: a local intercept and a global slope."""
    bw: int                   # bandwidth of the intercept surface
    b_std: float              # the slope, standardized units
    b: float                  # the slope, original units (M3)
    se: dict                  # original units, keyed "hc" and by Conley cutoff (km)
    p: dict                   # two-sided p-values, same keys
    ci: tuple                 # 95 percent interval of b at the headline cutoff
    yhat: np.ndarray          # standardized units
    resid: np.ndarray
    enp: float                # trace of the hat matrix
    aicc: float
    r2: float
    loo_r2: float             # R2 with each municipality left out of its own fit
    diff: float               # this slope minus the least squares slope, original units
    se_diff: float            # its Conley error at the headline cutoff
    p_diff: float
    b_between: float          # slope of the local mean of y on the local mean of x
    share_within: float       # share of the variance of x left after the local mean
    n: int


def search_floor(bw_min: int | None, n_vars: int = 2) -> float:
    """The floor the search actually starts from (mgwr default when None)."""
    return float(bw_min) if bw_min is not None else 40.0 + 2.0 * n_vars


def distances(coords) -> np.ndarray:
    """Euclidean distances between every pair of points, in the units of coords."""
    c = np.asarray(coords, dtype=float)
    return np.sqrt(((c[:, None, :] - c[None, :, :]) ** 2).sum(-1))


def bisquare_weights(dist: np.ndarray, bw: int, sorted_dist: np.ndarray | None = None
                     ) -> np.ndarray:
    """Row i holds the adaptive bisquare weights around i, as mgwr computes them.

    The bandwidth of row i is the distance to its bw-th nearest point, itself
    included, widened by KERNEL_EPS; a point at or beyond it gets zero weight.
    This is mgwr.kernels.Kernel(i, coords, bw, fixed=False,
    function="bisquare") for every i at once, which a test asserts.
    """
    s = np.sort(dist, axis=1) if sorted_dist is None else sorted_dist
    band = s[:, int(bw) - 1] * KERNEL_EPS
    w = (1.0 - (dist / band[:, None]) ** 2) ** 2
    w[dist >= band[:, None]] = 0.0
    return w


def smoother(dist: np.ndarray, bw: int, sorted_dist: np.ndarray | None = None) -> np.ndarray:
    """The local-mean smoother S: the bisquare weights of each row, summing to one."""
    w = bisquare_weights(dist, bw, sorted_dist)
    return w / w.sum(axis=1, keepdims=True)


def _r2(y: np.ndarray, yhat: np.ndarray) -> float:
    return float(1.0 - np.sum((y - yhat) ** 2) / np.sum((y - y.mean()) ** 2))


def fit_place(coords: np.ndarray, y, bw_min: int | None = C.MGWR_BW_MIN) -> PlaceFit:
    """Place alone, on the standardized index, bandwidth by exhaustive AICc search.

    The fitted value of each municipality is the kernel-weighted mean of the
    index around it: a geographically weighted regression on a constant alone,
    which is what mgwr's GWR returns for the same bandwidth (a test asserts it).
    """
    ys = E.standardize(y)
    n = ys.size
    dist = distances(coords)
    srt = np.sort(dist, axis=1)
    best = None
    for bw in range(int(search_floor(bw_min)), n + 1):
        S = smoother(dist, bw, srt)
        yhat = S @ ys
        k = float(np.trace(S))
        aicc = E.gaussian_aicc(float(np.sum((ys - yhat) ** 2)), n, k)
        if best is None or aicc < best[0]:
            best = (aicc, bw, yhat, k, np.diag(S).copy())
    aicc, bw, yhat, k, lev = best
    return PlaceFit(bw=bw, yhat=yhat, resid=ys - yhat, enp=k, aicc=aicc,
                    r2=_r2(ys, yhat), loo_r2=E.loo_r2(ys, yhat, lev),
                    self_weight=float(lev.mean()), n=n)


def mixed_at(S: np.ndarray, ys: np.ndarray, xs: np.ndarray) -> tuple:
    """The estimator of Speckman (1988) for one smoother S.

    Returns the slope b, the vector c with b = c'y, the fitted values S y +
    b (I - S) x, and the trace of the hat matrix S + (I - S) x c'. With S the
    global mean (every entry 1/n) this is ordinary least squares, a test
    asserts, and the trace is two.
    """
    xt = xs - S @ xs
    c = (xt - S.T @ xt) / float(xt @ xt)
    b = float(c @ ys)
    yhat = S @ ys + b * xt
    return b, c, yhat, float(np.trace(S) + xt @ c)


def fit_mixed(coords: np.ndarray, y, x, bw_min: int | None = C.MGWR_BW_MIN,
              cutoffs_km=C.CONLEY_CUTOFFS_KM, headline_km=C.CONLEY_KM) -> MixedFit:
    """Place and light with one slope, on standardized variables (Speckman 1988).

    The slope is b = c'y with c = (I - S)'(I - S) x / [x'(I - S)'(I - S) x].
    Its standard error sums c_i c_j e_i e_j over pairs of municipalities with
    the weights of `estimators.bartlett_weights` (the identity for "hc"),
    scaled by n / (n - tr H) as HC1 scales by n / (n - k). It treats the
    smoother as fixed, as the standard errors of a geographically weighted
    regression do.

    Three more quantities read the slope against the least squares slope of
    light alone (D-0040). Both slopes are linear in y, b = c'y and
    b_ols = a'y, so their difference is (c - a)'y, and its Conley error sums
    (c - a)_i (c - a)_j e_i e_j with the residuals of this model, which hold
    place fixed. The slope between neighbourhoods regresses the local mean of
    the index, S y, on the local mean of light, S x; the slope of this model is
    the one within them. `share_within` is the share of the variance of light
    that the local mean leaves, the variation this slope is identified from.
    """
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    ys, xs = E.standardize(y), E.standardize(x)
    n = ys.size
    dist = distances(coords)
    srt = np.sort(dist, axis=1)
    best = None
    for bw in range(int(search_floor(bw_min)), n + 1):
        b, c, yhat, k = mixed_at(smoother(dist, bw, srt), ys, xs)
        aicc = E.gaussian_aicc(float(np.sum((ys - yhat) ** 2)), n, k)
        if best is None or aicc < best[0]:
            best = (aicc, bw, b, c, yhat, k)
    aicc, bw, b, c, yhat, k = best
    S = smoother(dist, bw, srt)
    xt = xs - S @ xs
    leverage = np.diag(S) + xt * c
    e = ys - yhat
    scale = y.std() / x.std()
    df = n - k
    s = c * e
    se, p = {}, {}
    for key in ("hc", *cutoffs_km):
        if key == "hc":
            var = float(s @ s)
        else:
            var = float(s @ E.bartlett_weights(coords, key) @ s)
        if var <= 0:
            raise RuntimeError(f"the variance of the mixed-model slope is not positive ({key})")
        se_std = np.sqrt(var * n / df)
        se[key] = se_std * scale
        p[key] = float(2.0 * stats.t.sf(abs(b / se_std), df))
    half = stats.t.ppf(0.975, df) * se[headline_km]
    a = E.ols_slope_weights(xs)
    d = (c - a) * e
    se_diff = float(np.sqrt(d @ E.bartlett_weights(coords, headline_km) @ d * n / df))
    diff = float((c - a) @ ys)
    sy, sx = S @ ys, S @ xs
    b_between = float(E.ols_slope_weights(sx) @ sy)
    return MixedFit(bw=bw, b_std=b, b=b * scale, se=se, p=p,
                    ci=(b * scale - half, b * scale + half), yhat=yhat, resid=e,
                    enp=k, aicc=aicc, r2=_r2(ys, yhat), loo_r2=E.loo_r2(ys, yhat, leverage),
                    diff=diff * scale, se_diff=se_diff * scale,
                    p_diff=float(2.0 * stats.t.sf(abs(diff / se_diff), df)),
                    b_between=b_between * scale, share_within=float(np.var(xt) / np.var(xs)),
                    n=n)


def knn_weights(coords: np.ndarray, k: int = C.MORAN_K) -> np.ndarray:
    """Row-standardized weights on each point's k nearest neighbours, itself excluded."""
    d = distances(coords)
    np.fill_diagonal(d, np.inf)
    n = d.shape[0]
    w = np.zeros((n, n))
    nearest = np.argsort(d, axis=1, kind="stable")[:, :k]
    w[np.repeat(np.arange(n), k), nearest.ravel()] = 1.0 / k
    return w


def moran_i(e, coords: np.ndarray, k: int = C.MORAN_K,
            permutations: int = C.MORAN_PERMUTATIONS, seed: int = C.MORAN_SEED
            ) -> tuple[float, float]:
    """Moran's I of `e` on k-nearest-neighbour weights, with a permutation p-value.

    I = (n / S0) z'Wz / z'z with z the deviations from the mean. The p-value
    is the folded pseudo p-value of PySAL's esda: the share of random
    relabellings at least as extreme as the observed I, in its direction.
    """
    z = np.asarray(e, dtype=float).ravel()
    z = z - z.mean()
    w = knn_weights(coords, k)
    n, s0 = z.size, w.sum()
    stat = float(n / s0 * (z @ w @ z) / (z @ z))
    rng = np.random.default_rng(seed)
    sims = np.empty(permutations)
    for r in range(permutations):
        zp = rng.permutation(z)
        sims[r] = n / s0 * (zp @ w @ zp) / (zp @ zp)
    larger = int((sims >= stat).sum())
    if permutations - larger < larger:
        larger = permutations - larger
    return stat, (larger + 1.0) / (permutations + 1.0)


def local_r2(coords: np.ndarray, y, yhat, bw: float,
             kernel: str = C.MGWR["kernel"], fixed: bool = C.MGWR["fixed"]) -> np.ndarray:
    """The geographically weighted R2 of every location.

    R2_i = 1 - sum_j w_ij (y_j - yhat_j)^2 / sum_j w_ij (y_j - ybar_i)^2, with
    ybar_i the w-weighted mean of y around i (Fotheringham, Brunsdon and
    Charlton 2002, eqs 9.8 to 9.10). The weights come from mgwr's own Kernel,
    so the neighbourhood is exactly the one the library would use for a
    surface with bandwidth `bw`. Applied to a single-bandwidth GWR at its own
    bandwidth this reproduces GWRResults.localR2, which a test asserts.
    """
    y = np.asarray(y, dtype=float).ravel()
    resid2 = (y - np.asarray(yhat, dtype=float).ravel()) ** 2
    out = np.empty(y.size)
    for i in range(y.size):
        w = Kernel(i, coords, bw, fixed=fixed, function=kernel).kernel
        ybar = np.sum(w * y) / np.sum(w)
        out[i] = 1.0 - np.sum(w * resid2) / np.sum(w * (y - ybar) ** 2)
    return out


def fit_mgwr(coords: np.ndarray, y, x, bw_min: int | None = C.MGWR_BW_MIN,
             kernel: str = C.MGWR["kernel"],
             criterion: str = C.MGWR["criterion"]) -> MgwrFit:
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    n = y.size
    ys = E.standardize(y).reshape(-1, 1)
    xs = E.standardize(x).reshape(-1, 1)

    sel = Sel_BW(coords, ys, xs, multi=C.MGWR["multi"], kernel=kernel,
                 fixed=C.MGWR["fixed"])
    search = dict(criterion=criterion, search_method=C.MGWR["search_method"])
    if bw_min is not None:
        search["multi_bw_min"] = [bw_min]
    bw = np.asarray(sel.search(**search), dtype=float)
    res = MGWR(coords, ys, xs, sel, kernel=kernel, fixed=C.MGWR["fixed"],
               hat_matrix=True).fit()

    enp = np.asarray(res.ENP_j, dtype=float)
    crit = stats.t.ppf(1.0 - (C.SIG_ALPHA / enp) / 2.0, n - 1)
    crit_lib = np.asarray(res.critical_tval(), dtype=float)
    if not np.allclose(crit, crit_lib, rtol=0, atol=1e-10):
        raise RuntimeError(
            "mgwr's default critical t no longer equals t(1 - (alpha/ENP_j)/2); "
            f"got {crit_lib}, expected {crit}. M5 must be re-checked before the "
            "maps can be trusted.")
    crit_unc = float(stats.t.ppf(1.0 - C.SIG_ALPHA / 2.0, n - 1))

    t1 = res.tvalues[:, 1]
    filtered = res.filter_tvals()[:, 1]
    sig = np.abs(t1) > crit[1]
    if not np.array_equal(sig, filtered != 0):
        raise RuntimeError("the corrected significance flags disagree with "
                           "mgwr filter_tvals(); M5 must be re-checked")

    # The local R2 uses the kernel of the slope surface; the ordinary least
    # squares AICc and R2 are computed on the same standardized variables.
    yv = ys.ravel()
    yhat = np.asarray(res.predy, dtype=float).ravel()
    ols = E.ols_hc1(yv, xs.ravel())
    return MgwrFit(
        bw=bw, params_std=res.params, tvalues=res.tvalues, enp=enp,
        crit_corrected=crit, crit_uncorrected=crit_unc,
        b1=res.params[:, 1] * y.std() / x.std(),
        sig=sig, sig_unc=np.abs(t1) > crit_unc,
        aicc=float(res.aicc), r2=float(res.R2), resid=yv - yhat,
        local_r2=local_r2(coords, yv, yhat, bw[1], kernel=kernel),
        loo_r2=E.loo_r2(yv, yhat, np.diag(res.S)),
        aicc_ols=E.gaussian_aicc(ols.rss, n, 2), r2_ols=float(ols.r2),
        loo_r2_ols=E.ols_loo_r2(yv, xs.ravel()),
        bw_min=search_floor(bw_min), n=n,
    )


def local_frame(fit: MgwrFit, keys: pd.Series, names: pd.Series, panel: str,
                local_r2_place: np.ndarray) -> pd.DataFrame:
    """The section 4 local-estimates table for one panel."""
    return pd.DataFrame({
        C.unit_col(): keys.to_numpy(),
        C.name_col(): names.to_numpy(),
        "panel": panel,
        "b0": fit.params_std[:, 0],
        "b1_std": fit.params_std[:, 1],
        "b1_original": fit.b1,
        "t_b1": fit.tvalues[:, 1],
        "significant": fit.sig,
        "significant_uncorrected": fit.sig_unc,
        "local_r2": fit.local_r2,
        "local_r2_place": local_r2_place,
        "local_r2_gain": fit.local_r2 - local_r2_place,
    })


def _permuted_sd(coords, ys, xs, bw_min, kernel, criterion, seed) -> np.ndarray:
    """The spread of the local estimates after the points are shuffled once."""
    import warnings
    warnings.filterwarnings("ignore")
    perm = np.random.default_rng(seed).permutation(len(coords))
    sel = Sel_BW(coords[perm], ys, xs, multi=C.MGWR["multi"], kernel=kernel,
                 fixed=C.MGWR["fixed"], n_jobs=1)
    search = dict(criterion=criterion, search_method=C.MGWR["search_method"])
    if bw_min is not None:
        search["multi_bw_min"] = [bw_min]
    sel.search(**search)
    return np.std(sel.params, axis=0)


def spatial_variability(coords: np.ndarray, y, x, fit: MgwrFit,
                        bw_min: int | None = C.MGWR_BW_MIN,
                        permutations: int = C.VARIABILITY_PERMUTATIONS,
                        seed: int = C.VARIABILITY_SEED,
                        kernel: str = C.MGWR["kernel"],
                        criterion: str = C.MGWR["criterion"]) -> np.ndarray:
    """The Monte Carlo test of spatial variability, one p-value per surface.

    The test of the mgwr package (MGWRResults.spatial_variability, after
    Fotheringham, Yang and Kang 2017): shuffle the locations, so that any
    pattern in space is broken while the values stay the same, re-run the
    bandwidth search, and record the standard deviation of each surface. A
    surface varies over space beyond chance when its observed standard
    deviation is rarely matched. Two departures from the package, neither of
    which changes the test: each shuffle has its own seed, so the shuffles run
    in parallel and still give the same answer on every run, and the p-value
    counts the observed fit among the draws, (1 + #{sd* >= sd}) / (1 + R), so
    it can never be zero (D-0040).
    """
    from joblib import Parallel, delayed
    ys = E.standardize(y).reshape(-1, 1)
    xs = E.standardize(x).reshape(-1, 1)
    seeds = np.random.SeedSequence(seed).generate_state(permutations)
    sds = Parallel(n_jobs=-1)(delayed(_permuted_sd)(coords, ys, xs, bw_min, kernel,
                                                    criterion, int(s)) for s in seeds)
    sds = np.asarray(sds)
    observed = np.std(fit.params_std, axis=0)
    return (1.0 + (sds >= observed).sum(axis=0)) / (1.0 + permutations)
