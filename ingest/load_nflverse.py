"""
Load raw nflverse tables into workspace.ff via Databricks Connect.

Pulls weekly player stats, schedules, and fantasy player IDs with nflreadpy,
converts Polars -> pandas -> Spark, and overwrites the raw tables.
No column renames/filters — this is the raw landing layer.
"""

import argparse
import sys

import nflreadpy as nfl
import pandas as pd
from databricks.connect import DatabricksSession


def parse_seasons(text: str) -> list[int]:
    """Parse '2022-2026' or '2022,2023,2024' into a list of years."""
    text = text.strip()
    if "-" in text and "," not in text:
        start, end = text.split("-", 1)
        return list(range(int(start), int(end) + 1))
    return [int(part.strip()) for part in text.split(",") if part.strip()]


def polars_to_pandas(df) -> pd.DataFrame:
    """Convert a Polars DataFrame to pandas (project convention)."""
    return df.to_pandas()


def pandas_to_spark(spark, pdf: pd.DataFrame, label: str):
    """Build a Spark DataFrame from pandas. On failure, print diagnostics and stop."""
    try:
        return spark.createDataFrame(pdf)
    except Exception as exc:
        print(f"[{label}] spark.createDataFrame failed: {exc}")
        print(f"[{label}] object column dtypes:")
        for col in pdf.columns:
            if pdf[col].dtype == "object":
                print(f"  {col}: {pdf[col].dtype}")
        raise SystemExit(1) from exc


def write_table(spark, pdf: pd.DataFrame, table: str, label: str) -> None:
    """Overwrite a Unity Catalog table with the given pandas frame."""
    sdf = pandas_to_spark(spark, pdf, label)
    # overwrite + overwriteSchema = safe to rerun even if column types shift
    (
        sdf.write.mode("overwrite")
        .option("overwriteSchema", "true")
        .saveAsTable(table)
    )


def print_table_summary(
    spark,
    table: str,
    pdf: pd.DataFrame | None = None,
    player_stats: bool = False,
) -> None:
    """Print Spark row count + pandas col count; season/week range for player stats."""
    rows = spark.read.table(table).count()
    cols = pdf.shape[1] if pdf is not None else len(spark.read.table(table).columns)
    print(f"{table}: rows={rows}, cols={cols}")
    if player_stats and pdf is not None:
        if "season" in pdf.columns:
            print(f"  season min={pdf['season'].min()}, max={pdf['season'].max()}")
        if "week" in pdf.columns:
            print(f"  week min={pdf['week'].min()}, max={pdf['week'].max()}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Load raw nflverse data into workspace.ff")
    parser.add_argument(
        "--seasons",
        default="2022-2026",
        help="Season range or list, e.g. 2022-2026 or 2024,2025 (default: 2022-2026)",
    )
    args = parser.parse_args()
    seasons = parse_seasons(args.seasons)
    print(f"seasons: {seasons}")

    # --- load from nflverse (Polars) ---
    print("loading player stats (week)...")
    stats_pl = nfl.load_player_stats(seasons=seasons, summary_level="week")
    print("loading schedules...")
    schedules_pl = nfl.load_schedules(seasons=seasons)
    print("loading ff_playerids...")
    ids_pl = nfl.load_ff_playerids()

    # --- Polars -> pandas ---
    stats_pd = polars_to_pandas(stats_pl)
    schedules_pd = polars_to_pandas(schedules_pl)
    ids_pd = polars_to_pandas(ids_pl)

    # --- write to Databricks (overwrite) ---
    spark = DatabricksSession.builder.serverless().getOrCreate()

    print("writing workspace.ff.raw_player_stats...")
    write_table(spark, stats_pd, "workspace.ff.raw_player_stats", "raw_player_stats")
    print("writing workspace.ff.raw_schedules...")
    write_table(spark, schedules_pd, "workspace.ff.raw_schedules", "raw_schedules")
    print("writing workspace.ff.raw_ff_ids...")
    write_table(spark, ids_pd, "workspace.ff.raw_ff_ids", "raw_ff_ids")

    # --- summaries: row counts from the saved Spark tables ---
    print()
    print_table_summary(
        spark, "workspace.ff.raw_player_stats", stats_pd, player_stats=True
    )
    print_table_summary(spark, "workspace.ff.raw_schedules", schedules_pd)
    print_table_summary(spark, "workspace.ff.raw_ff_ids", ids_pd)

    return 0


if __name__ == "__main__":
    sys.exit(main())
