-- MAE by position: B0 baseline vs Sleeper projections, 2026 weeks 4-12
-- MAE = avg of |projection - actual fantasy points|, lower is better
-- only counts games where Sleeper projected >= 5 and the player played (has a player_week row)
-- NULL b0 rows dropped so both are scored on the same games (AVG would only skip them for B0)
-- sleeper_id is a double in raw_ff_ids, so cast to BIGINT then STRING to match Sleeper's text id
-- 1,600 player-weeks as of Dec 27 (QB 255, RB 447, WR 616, TE 282), no duplicates
-- B0 / Sleeper: QB 6.56 / 5.66, RB 6.05 / 5.69, WR 5.83 / 5.53, TE 5.32 / 4.95

SELECT COUNT(*) AS player_weeks, b.position,
       ROUND(AVG(ABS(b0_projection-b.fantasy_points)), 2) AS b0_mae, ROUND(AVG(ABS(s.pts_ppr-b.fantasy_points)), 2) AS sleeper_mae
FROM workspace.ff.b0_projections b
JOIN workspace.ff.raw_ff_ids i ON b.player_id = i.gsis_id
JOIN workspace.ff.raw_sleeper_proj s ON CAST(CAST(i.sleeper_id AS BIGINT) AS STRING) = s.sleeper_player_id AND s.season = b.season AND s.week = b.week
WHERE b.season = 2026 AND b.week BETWEEN 4 AND 12 AND s.pts_ppr >= 5 AND b.b0_projection IS NOT NULL
GROUP BY b.position