-- player_week (silver): one row per player per game.
-- Regular season only (filtered by season_type, not week number), QB/RB/WR/TE only.
-- fantasy_points = my Sleeper league's scoring (raw_league_scoring), keys mapped by hand to nflverse columns. 
-- COALESCE(x, 0): a missing stat means it didn't happen.
-- Checked Dec 6, 2026: matches Sleeper points for week 12 top 10, a QB with an INT, and a negative-yards case (Mariota -0.30).

CREATE OR REPLACE TABLE workspace.ff.player_week AS
SELECT player_id, player_name, position, team, opponent_team, season, week,
    COALESCE(passing_yards, 0)              * 0.04
  + COALESCE(passing_tds, 0)                * 4
  + COALESCE(passing_interceptions, 0)      * -1
  + COALESCE(passing_2pt_conversions, 0)    * 2
  + COALESCE(rushing_yards, 0)              * 0.1
  + COALESCE(rushing_tds, 0)                * 6
  + COALESCE(rushing_2pt_conversions, 0)    * 2
  + COALESCE(receptions, 0)                 * 1
  + COALESCE(receiving_yards, 0)            * 0.1
  + COALESCE(receiving_tds, 0)              * 6
  + COALESCE(receiving_2pt_conversions, 0)  * 2
  + (  COALESCE(sack_fumbles_lost, 0)
     + COALESCE(rushing_fumbles_lost, 0)
     + COALESCE(receiving_fumbles_lost, 0)) * -2
  + COALESCE(special_teams_tds, 0)          * 6
  AS fantasy_points
FROM workspace.ff.raw_player_stats
WHERE season_type = 'REG'
  AND position IN ('QB', 'RB', 'WR', 'TE');