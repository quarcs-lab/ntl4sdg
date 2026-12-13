"""Run every sandbox example (site/src/assets/sandbox.js) with CPython and check what it reproduces.

    python site/build/tools/check_sandbox.py

Each example runs in a temporary folder holding data/clean/municipalities.csv, with show_map() replaced by a
check that it received 343 values. The least squares example must print the package's slopes and Conley
errors, and the out-of-sample example the package's left-out R2 and bandwidths (data/clean/*_fits.csv).
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
JS = (ROOT / "site/src/assets/sandbox.js").read_text(encoding="utf-8")
EX = dict(re.findall(r"\n    (\w+): \[L\(.*?\), HEAD \+ `([\s\S]*?)`\]", JS))


def main() -> int:
    bad, maps = [], []

    def show_map(values, title=""):
        s = values if isinstance(values, pd.Series) else pd.Series(list(values))
        maps.append((title, len(s), int(s.notna().sum())))
        if len(s) != 343:
            bad.append(f"show_map got {len(s)} values")

    ols = pd.read_csv(ROOT / "data/clean/ols_fits.csv").query("arm == 'baseline'").set_index("panel")
    place = pd.read_csv(ROOT / "data/clean/place_fits.csv").set_index("panel")
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy2(ROOT / "data/clean/municipalities.csv", tmp)
        os.chdir(tmp)
        try:
            for name in ("data", "ols", "loo", "map"):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    exec(compile(EX[name], f"<{name}>", "exec"), {"show_map": show_map, "__name__": "__main__"})
                text = buf.getvalue()
                print(f"--- {name}\n{text.rstrip()}")
                if name == "ols":
                    for p in ("initial", "final", "change"):
                        want = f"{p:8s} 200 km  slope {ols.loc[p, 'b']:.3f}  HC1 {ols.loc[p, 'se_b']:.3f}  Conley {ols.loc[p, 'se_b_conley200']:.3f}"
                        if want not in text:
                            bad.append(f"ols example: expected {want!r}")
                if name == "loo":
                    for p in ("initial", "final", "change"):
                        want = f"place alone {place.loc[p, 'loo_r2_place']:.3f} ({int(place.loc[p, 'bw_place'])} neighbours)"
                        if want not in text:
                            bad.append(f"loo example, {p}: expected {want!r}")
        finally:
            os.chdir(cwd)
    print("maps:", maps)
    for b in bad:
        print("FAIL", b)
    return 1 if bad or len(EX) != 4 else 0


if __name__ == "__main__":
    sys.exit(main())
