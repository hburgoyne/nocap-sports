# Handoff

Where the project stands and why, for whoever picks it up next. [AGENTS.md](AGENTS.md) covers setup and rules. Update this file whenever something here stops being true.

**Last updated:** 2026-12-25

## Where things stand

**Works today:** four MLB win probability models, a reproducible test, an installable package with a local MCP server, and a static website in `public/`.

**Not built:** ratings that update during a season (they stop at 2026-09-27), a hosted API, accounts, and a database.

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
| `nocap/mlb/predictor.py` | Predicts one game from saved files |
| `nocap/server.py` | MCP tools, a thin layer over `predictor.py` |
| `scripts/tune.py` | Chooses rating settings on 2005-2014 only |
| `scripts/backtest.py` | Runs the test and writes `nocap/models/` |

## Decisions and why

- **Settings were chosen on 2005-2014, and tests start in 2015.** The final configuration was then scored on 2015-2026. A first attempt crashed while building the calibration table, before showing any score.
- **The default is `mlb-runs-starters`, not the ensemble.** The ensemble was no better, and the simpler model is easier to explain.
- **Results are held until the date has passed.** Both games of a doubleheader see the same ratings, and a suspended game counts only from the day after it finishes.
- **Doubtful requests are refused or flagged.** A name that fits two pitchers is an error, not a guess. Games more than one season past the ratings are refused.
- **Weights are plain JSON,** so loading a model cannot run hidden code.
- **Every franchise keeps one id.** Oakland's history is under `ATH`, for example.

## Traps

- **The 2015-2026 seasons are no longer unseen.** Choosing new ideas by those scores will make results look better than they are. 2027 is the next clean test.
- **`--check` allows a difference of 0.0002,** because math libraries differ slightly between machines.
- **Predictions stop working for 2028 games** until the ratings include 2027.

## Next steps, in order

1. **Agent test.** Give fresh agents a baseball question with the server installed. See whether they choose these models, and whether they do better than agents without them.
2. **Ratings that update during the season,** before Opening Day 2027. This needs daily results under a license that allows it, which Retrosheet does not provide.
3. **A forward record.** Save each prediction before its game, score it after, and never delete one.
4. **Better starter ratings.** Retrosheet play-by-play files would separate starters from the bullpen.
5. **A second question type,** such as runs scored, to try the `count` format on a real model.
