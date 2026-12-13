# The replication tier

This is the check a referee runs.
It takes `data/clean/`, which is what the replication package ships, re-runs the analysis on it in a sandbox, and compares every regenerated exhibit against the committed one.
The question it answers is narrow and important: does the data we published actually rebuild the paper we published.

Nothing here runs as part of `code/run_all.py`, and the sandbox under `scripts/replication/_run/` is git-ignored.

## Running it

```
.venv/bin/python scripts/replication/run_replication.py
.venv/bin/python scripts/replication/run_replication.py --keep
```

A successful run ends with:

```
OK    every table and macro reproduces byte for byte from data/clean/; committed outputs unchanged
```

The run takes about two and a half minutes, almost all of it the multiscale bandwidth search.

## No adapter for the estimates

`data/clean/municipalities.parquet` is the analysis frame with only its columns reordered.
`code/03_analyze.py` reads that frame and nothing else, so staging the clean copy at the path `config.DERIVED` points to is the entire adapter for every table and macro.
If a conversion step were needed here, then "the clean data reproduces the paper" would be a claim about this script rather than a claim about the analysis.

## One staging step for the maps

Figure 2 draws polygons, and the clean package does not repeat them, because they are the committed raw boundary files.
The sandbox projects and simplifies those two files with the constants in `code/config.py`, exactly as `code/01_build.py` does.
The figures are compared in their own tier for that reason.

## Copies, never symlinks

`config.ROOT` is derived from the location of `config.py` and calls `.resolve()`.
A symlinked `code/` directory would therefore resolve back to the repository, and the regenerated exhibits would be written straight over the committed ones.
The fixture switch `NTL_FIXTURES` is also cleared before each stage runs, because a leaked switch would turn a pass here into a pass on synthetic data.

## Two tiers, because not everything must reproduce byte for byte

| Tier | Rule |
|---|---|
| A | Must be byte-identical: every table, every CSV in `tables/`, and the macro file. |
| C | Compared, but not required to match, because a figure depends on the matplotlib build as well as on the data. |

## What this tier cannot reach

A successful run proves that the shipped data rebuilds the shipped exhibits.
It does not prove that the shipped data is right, because both the paper and the replication read the same frame.
The raw files are gated by `code/02_validate.py` and the estimates by `scripts/audit/`, so the three tiers answer three different questions.
