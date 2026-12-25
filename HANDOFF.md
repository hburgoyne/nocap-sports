# Handoff

Where the project stands and why, for whoever picks it up next. [AGENTS.md](AGENTS.md) covers setup and rules. Update this file whenever something here stops being true.

**Last updated:** 2026-12-25

## Where things stand

**Works today:** four MLB win probability models, a reproducible test, an MCP server that runs hosted or locally, and a static website in `public/`.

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
- **Weights are plain JSON,** so loading a model cannot run hidden code.
- **The hosted server keeps no state and logs no questions.** It records only the tool name and whether it worked.
- **Every franchise keeps one id.** Oakland's history is under `ATH`, for example.

## Traps

- **The 2015-2026 seasons are no longer unseen.** Choosing new ideas by those scores will make results look better than they are. 2027 is the next clean test.
- **`--check` allows a difference of 0.0002,** because math libraries differ slightly between machines.
- **Claude's apps share addresses.** Hosted calls from many people can come from the same IP address, so a tight per-address limit would block everyone.
- **Predictions stop working for 2028 games** until the ratings include 2027.

## Next steps, in order

1. **Agent test.** Give fresh agents a baseball question with the server installed. See whether they choose these models, and whether they do better than agents without them.
2. **Uncertainty with every probability.** See below. It needs no new data.
3. **Ratings that update during the season,** before Opening Day 2027. This needs daily results under a license that allows it, which Retrosheet does not provide.
4. **A forward record.** Save each prediction before its game, score it after, and never delete one.
5. **Better starter ratings.** Retrosheet play-by-play files would separate starters from the bullpen.
6. **A second question type,** such as runs scored, to try the `count` format on a real model.

## Planned: how sure is the estimate?

A 50% estimate can mean two well-understood, even teams, or that little is known. The probability alone cannot tell them apart, so predictions should also say how far the estimate could move.

**The first version** adds a range: where the estimate would land 80% of the time once the missing facts are known. It covers two causes, reported separately:

- **Missing inputs,** such as an unannounced starter. Run the model over the pitchers who might start.
- **Thin history,** such as a new pitcher or the first weeks of a season. Run the model over the ratings that fit the evidence.

An early check on 2027 matchups with no starters named, counting each team's 2026 starters equally: White Sox-Braves and Mariners-Phillies both come out near 50%. The middle 80% of pitcher pairings runs from 50% to 52% for the first, and from 47% to 55% for the second.

**How to test it.** One result cannot show whether a range was right, so do not score it on wins. Hide the starters in past games, predict a range, then reveal them. An 80% range should hold the updated estimate about 80% of the time, and wide ranges should move more than narrow ones. Do the same by predicting games from ratings that are weeks old. Develop on 2005-2014.

**Prior work:** [Brill, Yurko, and Wyner](https://arxiv.org/abs/2406.16171) show that common ways of putting ranges on win probability come out too narrow.
