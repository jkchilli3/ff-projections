"""
Smoke-test the three external systems this project needs:
  1) nflreadpy (nflverse data on your laptop)
  2) Sleeper API (public HTTP from your laptop)
  3) Databricks Connect (Spark SQL runs on serverless; client stays local)

Auth for Databricks comes from ~/.databrickscfg (never from this repo).
"""

import sys

import requests


def check_nflreadpy() -> None:
    """Load the 2026 NFL schedule via nflreadpy and print its shape."""
    import nflreadpy as nfl

    # Returns a Polars DataFrame; shape is (n_rows, n_cols).
    schedule = nfl.load_schedules(2026)
    print(f"  schedule shape: {schedule.shape}")


def check_sleeper() -> None:
    """Hit Sleeper's NFL state endpoint and print the current week."""
    url = "https://api.sleeper.app/v1/state/nfl"
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    state = response.json()
    print(f"  current week: {state.get('week')}")


def check_databricks() -> None:
    """Open a serverless Spark session, print current_user, require workspace.ff."""
    from databricks.connect import DatabricksSession

    # Uses DEFAULT profile in ~/.databrickscfg (host + OAuth via CLI).
    spark = DatabricksSession.builder.serverless().getOrCreate()

    user = spark.sql("SELECT current_user() AS user").collect()[0]["user"]
    print(f"  current_user: {user}")

    # Unity Catalog: catalog=workspace, schema=ff
    schemas = spark.sql("SHOW SCHEMAS IN workspace LIKE 'ff'").collect()
    if not schemas:
        raise RuntimeError("schema workspace.ff does not exist")
    print("  schema workspace.ff: exists")


def run_check(name: str, fn) -> bool:
    """Run one check; print PASS/FAIL. Return True on success."""
    print(f"\n[{name}]")
    try:
        fn()
        print("PASS")
        return True
    except Exception as exc:
        print(f"FAIL: {exc}")
        return False


def main() -> int:
    results = [
        run_check("nflreadpy", check_nflreadpy),
        run_check("Sleeper", check_sleeper),
        run_check("Databricks", check_databricks),
    ]
    print()
    if all(results):
        print("All checks passed.")
        return 0
    print("One or more checks failed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
