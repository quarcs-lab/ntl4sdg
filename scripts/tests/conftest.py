"""The interlock: fixture mode is switched on before any test imports config.

`code/config.py` reads `NTL_FIXTURES` from the environment exactly once, at
import, and that single read decides where every path in the pipeline points.
With the switch on, the inputs resolve to the synthetic world under
`scripts/tests/fixtures/generated/` and every output resolves under
`data/derived/_fixture_run/`. With the switch off, they resolve to the real
GDO-Bolivia files and to the committed `tables/` and `figures/`.

Pytest imports this file before it imports any test module, so setting the
variable here is what makes it IMPOSSIBLE for a test run to overwrite the
committed outputs. The ordering is the whole mechanism, and it is fragile in
one specific way: a test module that imported `config` before this file ran
would bind the real paths and no later assignment could undo it. That is why
the switch is set at module scope below rather than inside a fixture, and why
no test module may import `config` at collection time through any other route.

The same file also puts `code/` on `sys.path`, so the tests import `config`,
`estimators`, `spatial` and `latexout` exactly as the pipeline stages do. Importing them
through a package shim instead would let a test pass against a module the
pipeline never loads.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

import pytest

# ORDER IS LOAD-BEARING. Set the switch, then put code/ on the path, then let
# any module-level import in a test file run.
os.environ["NTL_FIXTURES"] = "1"

ROOT = pathlib.Path(__file__).resolve().parents[2]
CODE = ROOT / "code"
if str(CODE) not in sys.path:
    sys.path.insert(0, str(CODE))

FIXTURE_DIR = pathlib.Path(__file__).resolve().parent / "fixtures"
GENERATED = FIXTURE_DIR / "generated"
PLANTED_TRUTH = GENERATED / "planted_truth.json"


@pytest.fixture(scope="session")
def repo_root() -> pathlib.Path:
    """The repository root, so no test has to count parent directories."""
    return ROOT


@pytest.fixture(scope="session")
def planted_truth() -> dict:
    """What `make_fixtures.py` says it planted in the synthetic world.

    Tests read the answer from this file rather than restating it, so the
    generator and the assertions cannot drift apart. A test that carried its
    own copy of the planted slope would keep passing after the generator
    changed, which is the failure mode this fixture exists to prevent.
    """
    if not PLANTED_TRUTH.exists():
        pytest.skip(f"{PLANTED_TRUTH} is absent; run make_fixtures.py first")
    return json.loads(PLANTED_TRUTH.read_text())


def pytest_report_header(config) -> list[str]:
    """Print the interlock on every run, so a green run says what it ran on."""
    import config as C          # noqa: PLC0415  (must follow the switch above)
    return [f"fixture mode: {C.FIXTURE_MODE}  inputs: "
            f"{C.RAW.relative_to(ROOT)}  outputs: "
            f"{C.TABLES.relative_to(ROOT)}"]
