"""Fetch the raw inputs from GDO-Bolivia and NTL4Bolivia at pinned commits, and prove them.

    .venv/bin/python code/tools/fetch_gdo.py            download what is missing
    .venv/bin/python code/tools/fetch_gdo.py --check    verify only; download nothing

This tool sits OUTSIDE the pipeline on purpose. The raw files are committed, so
`code/run_all.py` never touches the network and a clone reproduces the paper
offline. The tool exists for two moments only: the first download, and a
deliberate audit that the committed bytes are still the published ones.

THREE GUARANTEES.

1. PINNED, NOT FLOATING. Every URL names a commit SHA below, never `main`.
   GDO-Bolivia and NTL4Bolivia keep changing, and a URL on a branch would let
   a later rerun download different numbers under the same file name.
2. HASHED. `data/raw/MANIFEST.sha256` records the SHA-256 of every file. It is
   in `shasum` format, so `cd data/raw && shasum -a 256 -c MANIFEST.sha256`
   proves the same thing without Python.
3. NEVER OVERWRITES. `data/raw/` is read-only truth (CLAUDE.md section 10). A
   file already on disk is hashed and compared, and a mismatch is reported and
   left alone. Re-pinning to a newer commit is a methodological decision with a
   DECISIONS.md entry, made by deleting the files and the manifest on purpose,
   never something this tool does by itself.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "MANIFEST.sha256"

# Each source repository, frozen at one commit resolved with `gh api` / git.
SOURCES = {
    # The head of `main` on 2026-12-11.
    "gdo": ("quarcs-lab/gdo4bolivia", "cafe64edd3c73fbe67f625cd71fc2cd316a7f5d7"),
    # The head of `main` on 2026-12-11; the two rasters there match the
    # atlas's own rasters/SHA256SUMS.
    "ntl4bolivia": ("quarcs-lab/ntl4bolivia", "efab3638a5235e16939b1d765f48a5990cce15bc"),
}

# Local file name -> (source, path inside that repository).
FILES = {
    "sdg.csv": ("gdo", "data/sdg/map343/sdg.csv"),
    "ntl_viirs.csv": ("gdo", "data/ntl_viirs/map343/ntl_viirs.csv"),
    "map343.geojson": ("gdo", "geo/boundaries/map343.geojson"),
    "department.geojson": ("gdo", "geo/boundaries/department.geojson"),
    "ntl_viirslike_bolivia_2012.tif": ("ntl4bolivia",
                                       "rasters/viirs-like/ntl_viirslike_bolivia_2012.tif"),
    "ntl_viirslike_bolivia_2024.tif": ("ntl4bolivia",
                                       "rasters/viirs-like/ntl_viirslike_bolivia_2024.tif"),
}

# The 15 goal indices behind the Sustainable Development Index (issue #16).
# The Atlas publishes no index for SDG 12 or SDG 14. Each goal keeps its own
# folder, holding the panel and the two metadata files the Observatory writes
# for it: datapackage.json (variables, units, sources, licence) and README.md.
# The documentation of every goal is therefore its publisher's, pinned and
# hashed with the data, and nothing in it is typed by hand.
SDG_GOALS = ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10",
             "11", "13", "15", "16", "17")
for _g in SDG_GOALS:
    for _local, _remote in ((f"sdg{_g}.csv", f"map343/sdg{_g}.csv"),
                            ("datapackage.json", "datapackage.json"),
                            ("README.md", "README.md")):
        FILES[f"sdg_goals/sdg{_g}/{_local}"] = ("gdo", f"data/sdg{_g}/{_remote}")


def url(source: str, remote: str) -> str:
    repo, commit = SOURCES[source]
    return f"https://raw.githubusercontent.com/{repo}/{commit}/{remote}"


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_manifest() -> dict[str, str]:
    if not MANIFEST.exists():
        return {}
    out = {}
    for line in MANIFEST.read_text().splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            out[name.strip()] = digest
    return out


def write_manifest(digests: dict[str, str]) -> None:
    lines = [f"{digests[name]}  {name}" for name in sorted(digests)]
    MANIFEST.write_text("\n".join(lines) + "\n")


def download(name: str, source: str, remote: str) -> None:
    target = RAW / name
    tmp = target.with_suffix(target.suffix + ".part")
    repo, commit = SOURCES[source]
    print(f"  downloading {name} from {repo}@{commit[:7]}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url(source, remote), timeout=120) as resp:
        tmp.write_bytes(resp.read())
    tmp.rename(target)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="verify the files on disk against the manifest; download nothing")
    args = ap.parse_args(argv)

    manifest = read_manifest()
    problems: list[str] = []

    if args.check:
        if not manifest:
            print(f"FAIL  {MANIFEST.relative_to(ROOT)} is missing")
            return 1
        for name in FILES:
            path = RAW / name
            if not path.exists():
                problems.append(f"{name} is not on disk")
            elif name not in manifest:
                problems.append(f"{name} has no manifest entry")
            elif sha256(path) != manifest[name]:
                problems.append(f"{name} does not match its manifest hash")
        for p in problems:
            print("FAIL  " + p)
        if not problems:
            pins = ", ".join(f"{r}@{c[:7]}" for r, c in SOURCES.values())
            print(f"OK    all {len(FILES)} raw files match {MANIFEST.relative_to(ROOT)} "
                  f"(pinned to {pins})")
        return 1 if problems else 0

    RAW.mkdir(parents=True, exist_ok=True)
    digests = dict(manifest)
    for name, (source, remote) in FILES.items():
        path = RAW / name
        if path.exists():
            got = sha256(path)
            if name in manifest and got != manifest[name]:
                problems.append(f"{name} is on disk but does not match the manifest; "
                                "left untouched")
            else:
                digests[name] = got
                print(f"  kept {name} (already on disk)")
            continue
        download(name, source, remote)
        got = sha256(path)
        if name in manifest and got != manifest[name]:
            problems.append(f"{name} downloaded but its hash differs from the manifest")
        digests[name] = got

    if problems:
        for p in problems:
            print("FAIL  " + p)
        return 1
    write_manifest(digests)
    print(f"OK    {len(FILES)} raw files recorded in {MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
