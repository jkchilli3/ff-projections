-- max week per season, should be 22 for 2022-2025 (wks 19-22 are playoffs), 2026 = 13 as of Dec 4
SELECT season, MAX(week) AS max_week
FROM workspace.ff.raw_player_stats
GROUP BY season
ORDER BY season;

-- 2026 players per week, wk 13 = 66 on Dec 4 (TNF only), full week ~ 900-1000 rows
SELECT week, COUNT(*) AS player_rows
FROM workspace.ff.raw_player_stats
WHERE season = 2026
GROUP BY week
ORDER BY week;

-- sleeper projections per week, 3118 rows every wk but only 329-398 with points as of Dec 4 (byes empty or 0)
-- totals vary by week, so past wks are real per-week projections not one snapshot repeated
-- if proj_rows doubles, the loader ran twice (table is append-only)
SELECT week,
       COUNT(*) AS proj_rows,
       COUNT_IF(pts_ppr > 0) AS rows_with_points,
       SUM(pts_ppr) AS total_points
FROM workspace.ff.raw_sleeper_proj
GROUP BY week
ORDER BY week;

-- player_week rows per position (expected Dec 6: QB 3047, WR 11454, RB 7250, TE 5811)
SELECT position, COUNT(*) AS games
FROM workspace.ff.player_week
GROUP BY position;
