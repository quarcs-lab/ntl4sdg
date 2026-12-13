"""Run each tested code snippet of the NTL4SDG page on the local replication package and store what it
prints, plus the plot it draws, as the snippet's expected output.

The snippet's own text is never changed. A scratch copy points BASE at the local project folder (read
only) and gains a hidden step that saves the open plot. Outputs go into snippets.json ("out", "img")
and out_<key>_<lang>.png in the page folder. The run fails if any output names a local path.

usage: python site/build/tools/run_snippets.py            (from the repository root)
       NTL4SDG_STATA=/path/to/stata-se python site/build/tools/run_snippets.py

Needs R (Rscript) and a licensed Stata for the R and Stata snippets. Author-run, not part of the site
build: snippets.json and the out_*.png files it writes are committed.
"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PAGE = ROOT / "site" / "src" / "assets"
WORK = HERE / "run"
REPO = str(ROOT) + "/"
URL = "https://raw.githubusercontent.com/quarcs-lab/ntl4sdg/main/"
PY = sys.executable
STATA = os.environ.get("NTL4SDG_STATA", "stata-se")
# A local path, or anything from a licence banner, must never reach the page.
BAD = re.compile(r"/(?:Users|home|private|tmp)/|[A-Z]:\\|licen[cs]|serial|university|statacorp", re.I)


def run_py(code, d):
    src = 'import matplotlib\nmatplotlib.use("Agg")\n' + code.replace(URL, REPO)
    src += '\nimport matplotlib.pyplot as _plt\nif _plt.get_fignums():\n    _plt.gcf().savefig("plot.png", dpi=144, bbox_inches="tight")\n'
    (d / "s.py").write_text(src)
    r = subprocess.run([PY, "-I", "s.py"], cwd=d, capture_output=True, text=True, timeout=1800)
    if r.returncode: raise RuntimeError(r.stderr[-2000:])
    return r.stdout


def run_r(code, d):
    src = 'png("plot.png", width = 1100, height = 900, res = 144)\n' + code.replace(URL, REPO) + '\ninvisible(dev.off())\n'
    (d / "s.R").write_text(src)
    r = subprocess.run(["Rscript", "--vanilla", "s.R"], cwd=d, capture_output=True, text=True, timeout=1800)
    if r.returncode: raise RuntimeError(r.stderr[-2000:])
    out = r.stdout
    return out


def run_stata(code, d):
    src = "set more off\n" + code.replace(URL, REPO)
    if "twoway" in code or "graph " in code:
        src += '\nquietly graph export "plot.png", width(1100) replace\n'
    (d / "s.do").write_text(src)
    r = subprocess.run([STATA, "-b", "do", "s.do"], cwd=d, capture_output=True, text=True, timeout=1800)
    log = (d / "s.log").read_text(errors="replace")
    if re.search(r"^r\(\d+\);", log, re.M) or "License not applicable" in log: raise RuntimeError("Stata failed")
    return stata_output(log)


def stata_output(log):
    """Keep what Stata prints, not the echo of the commands (lines '. ', '> ', '  2. ', ': ' and mata's
    own prompts), so the panel reads like the Python and R ones."""
    keep, in_mata = [], False
    body = log.split("\n. do s.do", 1)  # drop the banner, which names the licence holder
    if len(body) < 2: raise RuntimeError("Stata log without the do-file start")
    for ln in body[1].splitlines()[1:]:
        s = ln.rstrip()
        if s.startswith(". mata") or s.startswith("mata (type end"): in_mata = True; continue
        if in_mata:
            if s.startswith(": end") or s.startswith("end of do-file") or s.strip() == "end": in_mata = False
            continue
        if re.match(r"^\s*(\.|>|:)\s", s) or re.match(r"^\s*(\.|:)$", s) or re.match(r"^\s+\d+\.\s(?!\s*\|)", s): continue
        if re.match(r"^-{30,}$", s): continue  # mata's own banner line
        if s.startswith("end of do-file") or s.startswith("running ") or "profile.do" in s: continue
        keep.append(s)
    while keep and not keep[0].strip(): keep.pop(0)
    while keep and not keep[-1].strip(): keep.pop()
    out, blank = [], False
    for s in keep:
        if not s.strip():
            if blank: continue
            blank = True
        else: blank = False
        out.append(s)
    return "\n".join(out) + "\n"


def tidy_png(src, dst):
    """Re-save the plot without metadata, at most 900 px wide."""
    from PIL import Image
    im = Image.open(src).convert("RGB")
    if im.width > 900: im = im.resize((900, round(im.height * 900 / im.width)), Image.LANCZOS)
    im.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(dst, "PNG", optimize=True)


def main():
    sn = json.loads((PAGE / "snippets.json").read_text())
    if WORK.exists(): shutil.rmtree(WORK)
    WORK.mkdir()
    runners = {"py": run_py, "r": run_r, "stata": run_stata}
    for key, langs in sn.items():
        for lang, c in langs.items():
            c.pop("out", None); c.pop("img", None)
            if c["status"] not in ("ok", "ran"): print(f"skip {key}/{lang}: {c['status']}"); continue
            d = WORK / f"{key}_{lang}"; d.mkdir()
            out = runners[lang](c["code"], d)
            if BAD.search(out): raise SystemExit(f"local path in the output of {key}/{lang}:\n{out}")
            c["out"] = out.rstrip("\n")
            if (d / "plot.png").exists():
                name = f"out_{key}_{lang}.png"; tidy_png(d / "plot.png", PAGE / name); c["img"] = name
                from PIL import Image; c["imgw"], c["imgh"] = Image.open(PAGE / name).size
            print(f"ran {key}/{lang}: {len(c['out'].splitlines())} lines" + (f", plot {c.get('img')}" if c.get("img") else ""))
    (PAGE / "snippets.json").write_text(json.dumps(sn, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
