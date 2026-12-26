-- B0 baseline: each player's season-to-date avg fantasy points BEFORE each game
-- window ends at 1 PRECEDING so a game never uses its own score (no leakage)
-- partition by player_id not name, since different players can share a name
-- first game of each season = NULL (no earlier games), left as NULL not 0
-- rerun after rebuilding player_week. 28,586 rows, 2,999 NULLs as of Dec 25

CREATE OR REPLACE TABLE workspace.ff.b0_projections AS
SELECT player_id, player_name, position, season, week, fantasy_points, AVG(fantasy_points) OVER (
  PARTITION BY player_id, season
  ORDER BY week
  ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
) AS b0_projection
FROM workspace.ff.player_week
