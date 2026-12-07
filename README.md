# Fantasy football projections

## Summary

Weekly fantasy point projections for QB/RB/WR/TE under my Sleeper league's scoring, compared against Sleeper's own projections. Work in progress.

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

## Status

**Done**

- Ingestion scripts (`ingest/load_nflverse.py`, `ingest/load_sleeper.py`)
- Data checks (`sql/00_checks.sql`)
- `player_week` with fantasy points under my league's scoring
- Matched Sleeper's points for 10 spot-checked players in 2026 week 12

**Next**

- Season-to-date baseline vs Sleeper (MAE by position)
- Ridge regression per position
- Live projections for 2026 weeks 16–17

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
5. In Databricks, build `player_week` (`sql/10_player_week.sql`), then run `sql/00_checks.sql`.

## How this was built

Cursor's Agent wrote the plumbing (`scripts/`, `ingest/`), which I reviewed line by line. I wrote `sql/` and `model/` myself, using Claude as a tutor for hints and code review. `.cursor/rules/project.mdc` enforces that split.