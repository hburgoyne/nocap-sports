# Handoff

Where the project stands and why, for whoever picks it up next. [AGENTS.md](AGENTS.md) covers setup and rules. Update this file whenever something here stops being true.

**Last updated:** 2026-12-25

## Where things stand

**Works today:** four MLB win probability models, a tested range around every probability, a reproducible test, an MCP server that runs hosted or locally, and a static website in `public/`.

**Not built:** ratings that update during a season (they stop at 2026-09-27), accounts, and a database. Nothing stores usage: tool calls go to the host's logs, which are kept for about an hour on the current plan.

## How the code fits together

```
Retrosheet files -> data.py -> ratings.py -> models.py -> backtest.py -> nocap/models/
                                                                              |
                                            agent -> server.py -> predictor.py
```

| File | Job |
|---|---|
| `nocap/mlb/data.py` | Downloads, checks, and reads game logs |
| `nocap/mlb/ratings.py` | Moves team and pitcher ratings forward in time. Leaks would start here |
| `nocap/mlb/models.py` | Lists the models and fits them |
| `nocap/mlb/backtest.py` | Tests and scores them |
| `nocap/mlb/uncertainty.py` | Measures and tests the range around each probability |
| `nocap/mlb/predictor.py` | Predicts one game from saved files |
| `nocap/server.py` | MCP tools, a thin layer over `predictor.py`. Used locally and hosted |
| `api/index.py`, `vercel.json` | Serve those tools at `/mcp` |
| `scripts/tune.py` | Chooses rating settings on 2005-2014 only |
| `scripts/backtest.py` | Runs the test and writes `nocap/models/` |

## Decisions and why

- **Settings were chosen on 2005-2014, and tests start in 2015.** The final configuration was then scored on 2015-2026. A first attempt crashed while building the calibration table, before showing any score.
- **The default is `mlb-runs-starters`, not the ensemble.** The ensemble was no better, and the simpler model is easier to explain.
- **Results are held until the date has passed.** Both games of a doubleheader see the same ratings, and a suspended game counts only from the day after it finishes.
- **Doubtful requests are refused or flagged.** A name that fits two pitchers is an error, not a guess. Games more than one season past the ratings are refused.
- **Published scores use last season's ratings,** because the live models do. Until version 0.2.0 we published 0.6769, which assumed daily updates.
- **Ranges widen in August.** Last season's ratings are about twice as wrong about teams from then on, in both 2000-2014 and 2015-2026. With one width all year, August ranges held only 76% of win totals instead of 80%. We found the cutoff by looking at both eras, so the published test is slightly flattering.
- **Uncertainty is measured with ratings frozen.** Ratings that update after each game correct themselves, which hides how wrong they were.
- **Weights are plain JSON,** so loading a model cannot run hidden code.
- **The hosted server keeps no state and logs no questions.** It records only the tool name and whether it worked.
- **Every franchise keeps one id.** Oakland's history is under `ATH`, for example.

## Traps

- **The 2027 MLB season may start late.** Owners locked out the players on 2026-12-02. Opening Day was set for late March. Check before planning around it.
- **The 2015-2026 seasons are no longer unseen.** Choosing new ideas by those scores will make results look better than they are. 2027 is the next clean test.
- **`--check` allows a difference of 0.0002,** because math libraries differ slightly between machines.
- **Claude's apps share addresses.** Hosted calls from many people can come from the same IP address, so a tight per-address limit would block everyone.
- **Predictions stop working for 2028 games** until the ratings include 2027.

## Next steps, in order

1. **Agent test.** On 2026-12-25, 10 agents that had been told about the tool each answered one question. All 10 gave the right numbers with a range, and none misread the range. Still untested: whether agents that have never heard of No Cap choose it, and whether they do better than agents without it.
2. **Ratings that update during the season,** before Opening Day 2027. This needs daily results under a license that allows it, which Retrosheet does not provide.
3. **A forward record.** Save each prediction before its game, score it after, and never delete one.
4. **Uncertainty that differs by team.** Already tried, using ratings frozen before each season:
   - *Pitchers with short track records:* no harder to pin down than veterans.
   - *Star pitchers:* they looked twice as uncertain, but it was a bias. The ratings pull them too far toward average.
   - *Roster turnover:* teams with many new regulars looked harder to predict, by an amount that could still be chance. It would move a range by about one point, and we have no source for new rosters.
   - *Fresher ratings:* the biggest effect. Ratings updated within the month have about half the error, so step 2 will help most.
5. **Better starter ratings.** Retrosheet play-by-play files would separate starters from the bullpen. Also, in 2005-2014, pitchers with no earlier starts did worse than the model's average, by about 3 points of win probability.
6. **A second question type,** such as runs scored, to try the `count` format on a real model.
