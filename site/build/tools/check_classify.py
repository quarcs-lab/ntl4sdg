"""Check the site's Fisher-Jenks (site/src/assets/classify.js) against an exact reference.

classify.js finds the breaks with a divide-and-conquer dynamic programme, O(k n log n), so that a phone can classify
thirteen pooled years of a light statistic at once. This check runs it in node on every series the site classifies
(the indicators, the light statistics, the index and light in muni.json) and requires the same breaks as Fisher's
(1958) exact programme, O(k n^2), written here in numpy with the same rule for ties (the leftmost optimum).

It also reports mapclassify.FisherJenks. On series with many repeated values mapclassify 2.11 can return breaks whose
within-class sum of squares is slightly larger than the optimum; the check lists them, and fails only if classify.js
is ever worse than mapclassify.

    python site/build/tools/check_classify.py      (needs node; run after site/build/extras.py)
"""
from __future__ import annotations

import json
import subprocess
import sys
import warnings
from pathlib import Path

import mapclassify
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
DATA, JS = ROOT / "site" / "data", ROOT / "site" / "src" / "assets" / "classify.js"
K = 5


def series() -> list[tuple[str, list[float]]]:
    out, num = [], (lambda a: [np.nan if v is None else float(v) for v in a])
    for f in sorted(DATA.glob("ind_*.json")):
        v = json.loads(f.read_text())["values"]
        out += [(f"{f.stem} pooled", num(v["initial"]) + num(v["final"])), (f"{f.stem} change", num(v["change"]))]
    for f in sorted(DATA.glob("ls_*.json")):
        v = json.loads(f.read_text())["values"]
        pooled = [x for y in sorted(v) for x in num(v[y])]
        out += [(f"{f.stem} pooled", pooled), (f"{f.stem} pooled log", [np.log(x + 0.001) if x >= 0 else np.nan for x in pooled])]
    m = json.loads((DATA / "muni.json").read_text())
    for k, y in m["y"].items():
        out.append((f"index {k} pooled", num(y["2012"]) + num(y["2024"])))
    for p, x in m["x"].items():
        out.append((f"light {p}", num(x)))
    return out


def exact(values: list[float], k: int) -> list[float]:
    """Fisher's exact programme on sorted values: the upper bounds of the first k-1 classes (leftmost optimum)."""
    x = np.sort(np.asarray(values, float)); n = len(x)
    k = max(1, min(k, len(np.unique(x))))
    s1, s2 = np.concatenate([[0.0], np.cumsum(x)]), np.concatenate([[0.0], np.cumsum(x * x)])

    def ssd(i, j):  # sum of squared deviations of x[i..j], i an array
        m = j - i + 1; s = s1[j + 1] - s1[i]; d = s2[j + 1] - s2[i] - s * s / m
        return np.where(d > 0, d, 0.0)

    prev = ssd(np.zeros(n, int), np.arange(n)) if n else np.zeros(0)
    back = []
    for c in range(1, k):
        cur, b = np.full(n, np.inf), np.zeros(n, int)
        for j in range(c, n):
            i = np.arange(c, j + 1); v = prev[i - 1] + ssd(i, j); a = int(np.argmin(v))  # argmin: the first minimum
            cur[j], b[j] = v[a], i[a]
        back.append(b); prev = cur
    ub, j = [], n - 1
    for c in range(k - 1, 0, -1):
        i = back[c - 1][j]; ub.insert(0, float(x[i - 1])); j = i - 1
    return ub


def sse(x: np.ndarray, ub: list[float]) -> float:
    e = [-np.inf, *ub, np.inf]; t = 0.0
    for a, b in zip(e[:-1], e[1:]):
        g = x[(x > a) & (x <= b)]; t += float(((g - g.mean()) ** 2).sum()) if len(g) else 0.0
    return t


def main() -> None:
    S = series()
    finite = [[v for v in a if np.isfinite(v)] for _, a in S]
    node = f"""
const C = require({json.dumps(str(JS))}), S = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(S.map(a => C.jenks(a, {K}).ub)));"""
    js = json.loads(subprocess.run(["node", "-e", node], input=json.dumps(finite), capture_output=True, text=True, check=True).stdout)
    bad, mc_off = [], []
    warnings.filterwarnings("ignore", message="Numba not installed")
    for (name, _), x, ub in zip(S, finite, js):
        ref = exact(x, K)
        if ub != ref:
            bad.append(f"{name}: classify.js {ub}, exact {ref}")
        k = min(K, len(set(x)))
        if k > 1:
            mc = [float(v) for v in mapclassify.FisherJenks(np.array(x), k=k).bins[:-1]]
            if not np.allclose(mc, ub, rtol=0, atol=1e-9):
                a, b = sse(np.array(x), ub), sse(np.array(x), mc)
                mc_off.append((name, a, b))
                if a > b + 1e-9:
                    bad.append(f"{name}: classify.js sum of squares {a:.6f} is above mapclassify's {b:.6f}")
    print(f"{len(S)} series, k = {K}: classify.js equals the exact programme on {len(S) - sum('exact' in b for b in bad)}")
    print(f"mapclassify differs on {len(mc_off)}, each with a larger within-class sum of squares than classify.js:")
    for name, a, b in mc_off:
        print(f"  {name}: {a:.6f} (classify.js) against {b:.6f} (mapclassify)")
    if bad:
        print("FAIL\n" + "\n".join(bad[:10]))
        sys.exit(1)


if __name__ == "__main__":
    main()
