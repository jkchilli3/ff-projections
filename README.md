# Fantasy football projections

## Summary

Weekly fantasy point projections for QB/RB/WR/TE under my Sleeper league's scoring, compared against Sleeper's own projections. Work in progress.

## Results so far

Mean absolute error in fantasy points (lower is better), 2026 weeks 4–12, 1,600 player-weeks:

| Position | Player-weeks | Baseline | Sleeper |
|---|---|---|---|
| QB | 255 | 6.56 | 5.66 |
| RB | 447 | 6.05 | 5.69 |
| WR | 616 | 5.83 | 5.53 |
| TE | 282 | 5.32 | 4.95 |

The baseline is each player's season-to-date average before that week. Sleeper beats it at every position. It is the floor the ridge model has to beat.

Both are scored on the same games: Sleeper projected at least 5 points, the player played, and he had an earlier game that season. Sleeper's projections for these weeks were downloaded after the games.

## Stack

Python 3.12, Databricks Free Edition (Unity Catalog, Delta tables, SQL), Databricks Connect, nflverse via nflreadpy, Sleeper API.

## Data

All tables live in `workspace.ff`.

**Bronze**

- `raw_player_stats` — nflverse weekly player stats
- `raw_schedules` — nflverse game schedules
- `raw_ff_ids` — DynastyProcess / ffverse player ID crosswalk
- `raw_sleeper_proj` — Sleeper weekly projections (append-only snapshots)
- `raw_sleeper_stats` — Sleeper weekly actual stats
- `raw_league_scoring` — my league's Sleeper scoring settings (`stat_key`, `points`)

**Silver**

- `player_week` — one row per player-game with fantasy points under my league's scoring

**Gold**

- `b0_projections` — season-to-date average before each game (baseline)

## Status

**Done**

- Ingestion scripts (`ingest/load_nflverse.py`, `ingest/load_sleeper.py`)
- Data checks (`sql/00_checks.sql`)
- `player_week` with fantasy points under my league's scoring
- Matched Sleeper's points for 10 spot-checked players in 2026 week 12
- Season-to-date baseline (`sql/15_b0_projections.sql`)
- Baseline vs Sleeper, MAE by position (`sql/30_evaluation.sql`)

**Next**

- Live projections for 2026 week 17
- Ridge regression per position
- Backtest: train 2022–2024, validate 2025, test 2026

## How to run

1. Create and activate the venv, then install deps:
   ```bash
   /usr/local/bin/python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Log in to Databricks (OAuth in the browser):
   ```bash
   databricks auth login --profile DEFAULT
   ```
3. Copy `.env.example` to `.env` and set `SLEEPER_LEAGUE_ID`.
4. Run the loaders in order:
   ```bash
   python ingest/load_nflverse.py --seasons 2022-2026
   python ingest/load_sleeper.py --season 2026 --weeks 1-12
   ```
   **Warning:** `load_sleeper.py` appends projection snapshots. Don't rerun weeks that are already loaded, or projections get duplicated.
5. In Databricks, run `sql/10_player_week.sql`, `sql/00_checks.sql`, `sql/15_b0_projections.sql`, then `sql/30_evaluation.sql`.

## How this was built

Cursor's Agent wrote the plumbing (`scripts/`, `ingest/`), which I reviewed line by line. I write `sql/` and `model/` (not started yet) myself, using Claude as a tutor for hints and code review. `.cursor/rules/project.mdc` enforces that split.