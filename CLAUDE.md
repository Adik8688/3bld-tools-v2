# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Python tools for analysing 3BLD (blindfolded Rubik's cube) practice. Raw csTimer exports (two-phase timing: `P.1` = memo, `P.2` = execution) are enriched with per-scramble analysis (piece counts, twists/flips, parity, algorithm list, predicted exec/memo time) and aggregated into per-session stats.

## Running

All imports are absolute from `src.` (e.g. `from src.cube_utils.Pipeline import CubePipeline`), so run from the **repo root**, as modules:

```bash
python -m src.app                                   # full pipeline: preprocess CSVs, session stats, Google Sheets upload
python -m src.training.preprocessing                # only enrich new rows into outputs/csvs/all_data.csv
python -m src.training.upload              # only push both outputs to Google Sheets
python -m src.training.session_analysis             # only rebuild outputs/session_stats.csv
python -m src.training.analyze_scramble "R U R' ..."  # print cube, reconstruction and props for one scramble
```

Dependencies are pinned in `src/requirements.txt`, shared by the dev container (installed by `postCreateCommand`) and the Windows venv. There are no tests and no lint config (devcontainer installs the Ruff VS Code extension). `src/venv` is a Windows venv and is unusable in the Linux container.

`src/notebook.ipynb` runs with CWD = `src/` (relative paths like `outputs/...`, `models/...`); it trains `models/memo_model.pkl` (Ridge regression on `twists, flips, parity, corners, edges, buffers` → `memo_sec`) and plots session stats.

## Architecture

**`src/cube_utils/` — cube engine.** `CubePipeline(scramble).run()` chains three stages:
1. `Cube` — 3x3 sticker model (`faces` dict of 3x3 grids of sticker names like `UFR`). `PIECE_MAP` maps piece names to sticker coordinates; moves are implemented as strip rotations. `make_ncycle` / twist helpers are used by later stages to apply cycles.
2. `Solver` — produces a blind-solving reconstruction (cycles of targets per buffer), honoring config: buffer order, `cycle_break_order`, `memo_swap` (parity swap pair), `order` (e.g. `"ECCE"` = edges/corners memo+exec order), and whether flips/twists may break cycles.
3. `Analyzer` — computes `basic_properties()`, then `optimize_solution()` (smart flip/twist merging, optional `parity_shift`), renders a detailed reconstruction with per-alg timings, and `detailed_properties()` (move count, predicted exec time, TPS). Algorithm timings come from `src/xlsx/export_stats.xlsx` (one sheet per piece type, indexed by `Buffer;1st target;2nd target`), loaded once into a class-level cache.

**Config:** `config_manager.load_config()` is called at import time of Cube/Solver/Analyzer (module-level constants). Lookup order: `$MY_PACKAGE_CONFIG_DIR/config.json` → `src/config.json` → `cube_utils/default_config.json`. Changing config requires re-importing modules. `src/config.json` exists and is what normally gets loaded. Caveats with the fallback (only reached if it is missing): `default_config.json` lacks `parity_shift`, so importing Analyzer would raise KeyError, and `files("cube_utils")` fails when the package is imported as `src.cube_utils`.

**`src/training/` — data pipeline.**
- `preprocessing.py`: reads `src/input_data/csvs/*.csv` (`;`-separated), marks DNFs, dedupes by `md5(scramble + date)` against `entry_hash` in `outputs/csvs/all_data.csv`, runs the cube pipeline + memo model on only new rows, and appends per input file.
- `comment_metrics.py`: parses the csTimer comment `memo_score,exec_score,dnf_term` (scores 1-5) into columns of `all_data.csv`, keeping the raw `comment`. Allowed terms are `{"term": "category - name", "definition": ...}` entries under `dnf_reasons` in `config.json`; they are stored as `dnf_category` and `dnf_reason` (definition, or name while it is empty). Every run re-parses existing rows, so config changes apply to old data. Sessions get average scores and `most_common_dnf`.
- `session_analysis.py`: groups `all_data.csv` by date; computes accuracy, mean, and `exec_pr` / `memo_pr` / `combined_pr` (predicted/actual ratios averaged over the best half of successful solves, ranked by combined) into `outputs/session_stats.csv`.
- `upload.py`: overwrites the `All_solves` and `Sessions` sheets with the two output CSVs.
- `scramble_analysis.py` / `predictions.py`: thin wrappers around the pipeline and the pickled memo model.

**`src/utils/sheets_updater.py`** uploads a DataFrame to a Google Sheet via a service account in `src/utils/creds.json` (gitignored — never commit or print it).

**`watch_cstimer.ps1`** (repo root, Windows): polls Downloads for `csTimerExport_*.csv` files that appear after it starts, copies the latest one to `src/input_data/csvs` and runs `python -m src.app` with the venv (`venv`, `.venv` or `src/venv`). It exits after successfully processing a new export. `-Install` adds it to the user's Startup folder; logs go to `logs/` (gitignored).

**Data:** `input_data/csvs` (current season) and `csvs_old_25` (2025 data, used for model training) are gitignored; `outputs/` mirrors that split.


## GitHub
Any new feature should be commited to separate branch
Naming convention:
- issue: `issue/name/number`
- feature: `feature/name/number`
