"""Reproduce every table and figure in the paper from the raw data.

    python code/run_all.py              graceful: skip what cannot run, exit 0
    python code/run_all.py --strict     any skipped stage is a failure
    python code/run_all.py --fixtures   the whole pipeline on synthetic data

THREE MODES, AND WHY THERE ARE THREE.

Graceful is for a person who has just cloned the repository and may not have
the raw files yet. It reports what is missing and what that blocks, and it
promises in writing that the committed outputs were left alone. A pipeline that
crashes with a traceback teaches nothing about what to do next.

Strict is for continuous integration, where a skipped stage is exactly the
failure you want to hear about. Without it, a machine with no data would report
a green build for a pipeline that ran nothing.

Fixtures runs every stage end to end on a synthetic world of municipalities
with a spatially varying slope planted on purpose, writing only under `data/derived/_fixture_run/`.
That is what makes the pipeline testable without a two-minute wait and without
any risk to the committed `tables/` and `figures/`.

STAGES RUN AS SUBPROCESSES, NOT AS IMPORTS. `code/config.py` reads the fixture
switch from the environment once, at import, so fixture mode has to reach a
fresh interpreter. Running stages in this process would bind the real config
first and then quietly write synthetic results into the committed outputs.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import config as C          # noqa: E402

REAL_STAGES = ["01_build.py", "02_validate.py", "03_analyze.py",
               "04_figures.py", "05_export_clean.py"]
FIXTURE_STAGES = ["../scripts/tests/fixtures/make_fixtures.py"] + REAL_STAGES


def banner(lines: list[str]) -> None:
    width = max(len(x) for x in lines) + 2
    print("+" + "-" * width + "+")
    for line in lines:
        print("| " + line.ljust(width - 1) + "|")
    print("+" + "-" * width + "+")


def run_stage(stage: str, env: dict) -> None:
    path = (HERE / stage).resolve()
    print(f"=== running {pathlib.Path(stage).name} ===", flush=True)
    result = subprocess.run([sys.executable, str(path)], env=env, cwd=str(HERE.parent))
    if result.returncode != 0:
        raise SystemExit(
            f"{pathlib.Path(stage).name} exited {result.returncode}. "
            "Nothing after it ran, so the committed outputs are still "
            "consistent with the last successful run.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--strict", action="store_true",
                    help="treat a skipped stage as a failure (CI mode)")
    ap.add_argument("--fixtures", action="store_true",
                    help="run the whole pipeline on synthetic test data")
    args = ap.parse_args()

    env = dict(os.environ)
    if args.fixtures:
        env["NTL_FIXTURES"] = "1"
        print("=== fixture mode: writing only under "
              "data/derived/_fixture_run/ ===")
        for stage in FIXTURE_STAGES:
            run_stage(stage, env)
        print("=== done: the pipeline ran end to end on synthetic data ===")
        return

    env.pop("NTL_FIXTURES", None)
    status = C.data_status()
    skipped: list[str] = []

    if not status["raw_all"]:
        missing = [k for k, ok in status["raw_present"].items() if not ok]
        banner([
            f"Missing from {C.RAW.relative_to(C.ROOT)}/: {', '.join(missing)}.",
            "Ran: nothing.  Blocked: stages 01 to 05.",
            "Committed tables/ and figures/ are untouched.",
            "Restore with: .venv/bin/python code/tools/fetch_gdo.py",
        ])
        skipped = list(REAL_STAGES)
    else:
        print(f"=== input: {len(status['raw_present'])} raw files ({status['raw_mb']} MB) ===")
        for stage in REAL_STAGES:
            run_stage(stage, env)
        print("=== done: tables/ and figures/ regenerated from data/raw/ ===")

    if skipped and args.strict:
        raise SystemExit(
            f"--strict: {len(skipped)} stage(s) were skipped: "
            f"{', '.join(skipped)}")


if __name__ == "__main__":
    main()
