"""Check the tutorials' browser estimators (site/src/assets/learn.js) against the replication code.

    python site/build/tools/check_learn.py        (needs node and site/data/learn.json from site_data.py)

For 2012, 2024 and the change it compares, to a relative 1e-6:
  - the least squares slope, its HC1 error and its Conley errors at 100, 200 and 300 km, the R2 and the
    leave-one-out R2, with code/estimators.py;
  - place alone and place and light with one slope, each at its AICc bandwidth, with code/spatial.py;
  - a geographically weighted regression at 50 neighbours with the mgwr package (local slopes, effective
    number of parameters, AICc).
It also checks the values against the package's own CSV files where those report them. Exit 1 on any miss.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "code"))
import estimators as E  # noqa: E402
import spatial as S  # noqa: E402
from mgwr.gwr import GWR  # noqa: E402

TOL = 1e-6
bad: list[str] = []


def close(name, js, py):
    js, py = np.asarray(js, float), np.asarray(py, float)
    err = float(np.max(np.abs(js - py) / np.maximum(1.0, np.abs(py))))
    if not err <= TOL:
        bad.append(f"{name}: max relative difference {err:.2e}")
    return err


def main() -> int:
    js = json.loads(subprocess.run(["node", str(Path(__file__).with_name("learn_cli.cjs"))],
                                   check=True, capture_output=True, text=True).stdout)
    m = pd.read_csv(ROOT / "data/clean/municipalities.csv", dtype={"geo_id": str}).sort_values("geo_id")
    coords = m[["u", "v"]].to_numpy()
    ols_csv = pd.read_csv(ROOT / "data/clean/ols_fits.csv").query("arm == 'baseline'").set_index("panel")
    place_csv = pd.read_csv(ROOT / "data/clean/place_fits.csv").set_index("panel")
    worst = 0.0
    for p, j in js.items():
        y, x = m[f"y_{p}"].to_numpy(), m[f"x_{p}"].to_numpy()
        h = E.ols_hc1(y, x)
        worst = max(worst, close(f"{p} slope", j["b"], h.params.iloc[1]),
                    close(f"{p} HC1 se", [j["se_a"], j["se_b"]], h.bse.to_numpy()),
                    close(f"{p} R2", j["r2"], h.r2), close(f"{p} LOO R2", j["loo"], E.ols_loo_r2(y, x)))
        for km in (100, 200, 300):
            c = E.ols_conley(y, x, coords, km)
            worst = max(worst, close(f"{p} Conley {km}", j["conley"][str(km)], c.bse.iloc[1]))
            if abs(c.bse.iloc[1] - ols_csv.loc[p, f"se_b_conley{km}"]) > 5e-6:
                bad.append(f"{p}: Conley {km} differs from ols_fits.csv")
        pl = S.fit_place(coords, y)
        if j["place"]["bw"] != pl.bw:
            bad.append(f"{p} place bandwidth {j['place']['bw']} vs {pl.bw}")
        worst = max(worst, close(f"{p} place", [j["place"][k] for k in ("r2", "loo", "enp", "aicc", "self")],
                                 [pl.r2, pl.loo_r2, pl.enp, pl.aicc, pl.self_weight]))
        mx = S.fit_mixed(coords, y, x)
        if j["mixed"]["bw"] != mx.bw:
            bad.append(f"{p} mixed bandwidth {j['mixed']['bw']} vs {mx.bw}")
        worst = max(worst, close(f"{p} mixed", [j["mixed"][k] for k in ("b", "r2", "loo", "enp", "aicc")],
                                 [mx.b, mx.r2, mx.loo_r2, mx.enp, mx.aicc]))
        # the CSV files of the package, rounded to six decimals there
        if abs(pl.loo_r2 - place_csv.loc[p, "loo_r2_place"]) > 5e-6 or abs(h.params.iloc[1] - ols_csv.loc[p, "b"]) > 5e-6:
            bad.append(f"{p}: the replication code no longer matches its own CSV files")
        g = GWR(coords, E.standardize(y).reshape(-1, 1), E.standardize(x).reshape(-1, 1), 50,
                kernel="bisquare", fixed=False).fit()
        worst = max(worst, close(f"{p} GWR(50) slopes", j["gwr50"]["b1"], g.params[:, 1]),
                    close(f"{p} GWR(50) enp, AICc, R2", [j["gwr50"]["enp"], j["gwr50"]["aicc"], j["gwr50"]["r2"]],
                          [g.tr_S, g.aicc, g.R2]))
        print(f"{p:8s} slope {j['b']:.6f}  Conley200 {j['conley']['200']:.6f}  place bw {j['place']['bw']} "
              f"LOO {j['place']['loo']:.6f}  mixed bw {j['mixed']['bw']} b {j['mixed']['b']:.6f}")
    print(f"largest relative difference: {worst:.2e} (tolerance {TOL:g})")
    for b in bad:
        print("FAIL", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
