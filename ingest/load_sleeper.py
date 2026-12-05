"""
Load raw Sleeper league scoring, weekly projections, and weekly stats
into workspace.ff via Databricks Connect.

Reads SLEEPER_LEAGUE_ID from .env (never hard-code it).
Projections are appended as snapshots; stats replace only the weeks loaded.
"""

import argparse
import os
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests
from databricks.connect import DatabricksSession
from dotenv import load_dotenv
from pyspark.sql import functions as F

BASE = "https://api.sleeper.app"
POSITIONS = ["QB", "RB", "WR", "TE"]
SLEEP_SEC = 0.5
MAX_ATTEMPTS = 3  # original try + 2 retries


def parse_weeks(text: str) -> list[int]:
    """Parse '1-12' or '1,2,3' into a list of week numbers."""
    text = text.strip()
    if "-" in text and "," not in text:
        start, end = text.split("-", 1)
        return list(range(int(start), int(end) + 1))
    return [int(part.strip()) for part in text.split(",") if part.strip()]


def get_json(url: str, label: str):
    """GET JSON with 0.5s pacing and up to 2 retries. Returns None on odd/failed responses."""
    last_err = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        time.sleep(SLEEP_SEC)
        try:
            resp = requests.get(url, timeout=60)
            if resp.status_code != 200:
                last_err = f"HTTP {resp.status_code}"
                print(f"  [{label}] attempt {attempt}/{MAX_ATTEMPTS}: {last_err}")
                continue
            data = resp.json()
            # Undocumented endpoints can return unexpected shapes.
            if data is None:
                print(f"  [{label}] empty JSON null")
                return None
            return data
        except Exception as exc:
            last_err = str(exc)
            print(f"  [{label}] attempt {attempt}/{MAX_ATTEMPTS}: {last_err}")
    print(f"  [{label}] giving up after {MAX_ATTEMPTS} attempts ({last_err})")
    return None


def records_from_response(data) -> list[dict]:
    """Normalize list or dict-of-records API payloads into a list of dicts."""
    if data is None:
        return []
    if isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    if isinstance(data, dict):
        # Some Sleeper endpoints key by player_id.
        out = []
        for key, val in data.items():
            if isinstance(val, dict):
                row = dict(val)
                row.setdefault("player_id", key)
                out.append(row)
        return out
    print(f"  unexpected response type: {type(data).__name__}")
    return []


def flatten_player_row(record: dict, season: int, week: int, pulled_at: datetime) -> dict:
    """Flatten one Sleeper player record + stats dict into a wide row."""
    player = record.get("player") if isinstance(record.get("player"), dict) else {}
    stats = record.get("stats") if isinstance(record.get("stats"), dict) else {}

    position = player.get("position") or record.get("position")
    if not position:
        fantasy_pos = player.get("fantasy_positions") or []
        if isinstance(fantasy_pos, list) and fantasy_pos:
            position = fantasy_pos[0]

    row = {
        "season": int(record.get("season") or season),
        "week": int(record.get("week") or week),
        "sleeper_player_id": str(record.get("player_id") or ""),
        "position": position,
        "team": record.get("team") or player.get("team"),
        "pulled_at": pulled_at,
    }
    # Projected/actual stat columns — keep raw keys from the stats dict.
    for key, value in stats.items():
        row[key] = value
    return row


def load_league_scoring(league_id: str) -> pd.DataFrame:
    """Fetch league scoring_settings as a two-column (stat_key, points) frame."""
    url = f"{BASE}/v1/league/{league_id}"
    data = get_json(url, "league")
    if not isinstance(data, dict):
        raise RuntimeError("league endpoint did not return a JSON object")
    scoring = data.get("scoring_settings") or {}
    if not isinstance(scoring, dict):
        raise RuntimeError("scoring_settings missing or not a dict")
    rows = [{"stat_key": str(k), "points": v} for k, v in scoring.items()]
    return pd.DataFrame(rows, columns=["stat_key", "points"])


def load_projections(season: int, weeks: list[int]) -> pd.DataFrame:
    """Pull projections for QB/RB/WR/TE across weeks; return one flat DataFrame."""
    pulled_at = datetime.now(timezone.utc)
    rows = []
    for week in weeks:
        for pos in POSITIONS:
            url = (
                f"{BASE}/projections/nfl/{season}/{week}"
                f"?season_type=regular&position[]={pos}"
            )
            label = f"proj season={season} week={week} pos={pos}"
            data = get_json(url, label)
            for rec in records_from_response(data):
                rows.append(flatten_player_row(rec, season, week, pulled_at))
    if not rows:
        return pd.DataFrame(
            columns=[
                "season",
                "week",
                "sleeper_player_id",
                "position",
                "team",
                "pulled_at",
            ]
        )
    return pd.DataFrame(rows)


def load_stats(season: int, weeks: list[int]) -> pd.DataFrame:
    """Pull actual weekly stats (all players) and flatten like projections."""
    pulled_at = datetime.now(timezone.utc)
    rows = []
    for week in weeks:
        url = f"{BASE}/stats/nfl/{season}/{week}?season_type=regular"
        label = f"stats season={season} week={week}"
        data = get_json(url, label)
        for rec in records_from_response(data):
            rows.append(flatten_player_row(rec, season, week, pulled_at))
    if not rows:
        return pd.DataFrame(
            columns=[
                "season",
                "week",
                "sleeper_player_id",
                "position",
                "team",
                "pulled_at",
            ]
        )
    return pd.DataFrame(rows)


def table_exists(spark, table: str) -> bool:
    """Return True if the Unity Catalog table can be read."""
    try:
        spark.read.table(table).limit(0).collect()
        return True
    except Exception:
        return False


def pandas_to_spark(spark, pdf: pd.DataFrame, label: str):
    """Create a Spark DataFrame; print object dtypes and stop on failure."""
    if pdf.empty:
        # Spark needs an explicit schema-ish frame; keep empty write callers guarded.
        return spark.createDataFrame(pdf)
    try:
        return spark.createDataFrame(pdf)
    except Exception as exc:
        print(f"[{label}] spark.createDataFrame failed: {exc}")
        print(f"[{label}] object column dtypes:")
        for col in pdf.columns:
            if pdf[col].dtype == "object":
                print(f"  {col}: {pdf[col].dtype}")
        raise SystemExit(1) from exc


def write_scoring(spark, pdf: pd.DataFrame) -> None:
    """Overwrite league scoring table."""
    table = "workspace.ff.raw_league_scoring"
    sdf = pandas_to_spark(spark, pdf, "raw_league_scoring")
    (
        sdf.write.mode("overwrite")
        .option("overwriteSchema", "true")
        .saveAsTable(table)
    )
    print(f"wrote {table}: rows={spark.read.table(table).count()}")


def append_projections(spark, pdf: pd.DataFrame) -> None:
    """Append projection snapshot; mergeSchema adds new stat columns, never drops."""
    table = "workspace.ff.raw_sleeper_proj"
    if pdf.empty:
        print(f"no projection rows to append to {table}")
        return
    sdf = pandas_to_spark(spark, pdf, "raw_sleeper_proj")
    (
        sdf.write.mode("append")
        .option("mergeSchema", "true")
        .saveAsTable(table)
    )
    print(f"appended to {table}: batch_rows={len(pdf)}")


def replace_stats_weeks(spark, pdf: pd.DataFrame, season: int, weeks: list[int]) -> None:
    """
    Replace only the (season, week) rows being loaded.
    Keeps other weeks and never drops existing columns.
    """
    table = "workspace.ff.raw_sleeper_stats"
    if pdf.empty and not table_exists(spark, table):
        print(f"no stats rows and {table} does not exist; skipping")
        return

    new_sdf = pandas_to_spark(spark, pdf, "raw_sleeper_stats") if not pdf.empty else None

    if table_exists(spark, table):
        existing = spark.read.table(table)
        kept = existing.filter(
            ~((F.col("season") == season) & (F.col("week").isin(weeks)))
        )
        if new_sdf is not None:
            combined = kept.unionByName(new_sdf, allowMissingColumns=True)
        else:
            combined = kept
        (
            combined.write.mode("overwrite")
            .option("overwriteSchema", "true")
            .saveAsTable(table)
        )
    else:
        (
            new_sdf.write.mode("overwrite")
            .option("overwriteSchema", "true")
            .saveAsTable(table)
        )
    print(f"wrote {table}: rows={spark.read.table(table).count()}")


def print_proj_rows_per_week(pdf: pd.DataFrame, weeks: list[int]) -> None:
    """Show how many projection rows each week returned in this run."""
    print("\nprojections rows per week (this pull):")
    print(f"{'week':>4}  {'rows':>6}")
    for week in weeks:
        n = int(pdf.loc[pdf["week"] == week].shape[0]) if not pdf.empty else 0
        print(f"{week:>4}  {n:>6}")


def main() -> int:
    load_dotenv()  # reads .env into env vars; we never open/print the file

    parser = argparse.ArgumentParser(description="Load raw Sleeper data into workspace.ff")
    parser.add_argument("--season", type=int, required=True, help="NFL season, e.g. 2026")
    parser.add_argument(
        "--weeks",
        required=True,
        help="Week range or list, e.g. 1-12 or 1,2,3",
    )
    args = parser.parse_args()
    season = args.season
    weeks = parse_weeks(args.weeks)

    league_id = os.getenv("SLEEPER_LEAGUE_ID")
    if not league_id:
        print("SLEEPER_LEAGUE_ID is missing. Put it in .env (see .env.example).")
        return 1

    print(f"season={season} weeks={weeks}")

    print("loading league scoring...")
    scoring_pd = load_league_scoring(league_id)

    print("loading projections...")
    proj_pd = load_projections(season, weeks)

    print("loading stats...")
    stats_pd = load_stats(season, weeks)

    spark = DatabricksSession.builder.serverless().getOrCreate()

    print("writing scoring...")
    write_scoring(spark, scoring_pd)

    print("appending projections...")
    append_projections(spark, proj_pd)

    print("writing stats (replace loaded weeks)...")
    replace_stats_weeks(spark, stats_pd, season, weeks)

    print_proj_rows_per_week(proj_pd, weeks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
