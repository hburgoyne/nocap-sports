# Handoff

For whoever picks this up next, person or agent. Update it in the same change whenever something here stops being true.

**Last updated:** 2026-12-24

## Where things stand

| Piece | State |
|---|---|
| Prediction and model card formats | Done, version 0.1 |
| MLB game data, 1995-2026 | Done. Downloaded on demand and checked against saved hashes |
| Four MLB win probability models | Done, version 0.1.0. Default is `mlb-runs-starters` |
| Walk-forward test, 2015-2026 | Done. 27,621 games |
| Local MCP server | Done. Six read-only tools |
| Website | A static page, served from `public/` |
| Live ratings during a season | **Not built.** Ratings stop at 2026-09-27 |
| Hosted API, accounts, database | **Not built** |

## Get running

```bash
pip install -r requirements-dev.txt
pytest                               # about 5 seconds, no downloads
python scripts/backtest.py --check   # downloads about 80 MB once, then reruns the full test
python -m nocap.server               # local MCP server over stdio
```

## How the code fits together

```
Retrosheet files -> data.py -> ratings.py -> models.py -> backtest.py -> results/, models/
                                                                              |
                                            agent -> server.py -> predictor.py
```

| File | Job |
|---|---|
| `nocap/mlb/data.py` | Downloads, checks, and reads game logs |
| `nocap/mlb/ratings.py` | Moves team and pitcher ratings forward in time. Leaks would start here |
| `nocap/mlb/models.py` | Lists the models and fits them |
| `nocap/mlb/backtest.py` | Walk-forward testing and scoring |
| `nocap/mlb/predictor.py` | Predicts one game from saved files, without downloads |
| `nocap/server.py` | MCP tools, a thin layer over `predictor.py` |
| `scripts/tune.py` | Chooses rating settings on 2005-2014 only |
| `scripts/backtest.py` | Runs the test and writes every generated file |

Generated files, never edited by hand: `results/*.json`, `models/*/card.json`, `models/*/weights.json`, `models/mlb-ratings.json`.

## Decisions and why

- **Settings were chosen on 2005-2014, and tests start in 2015.** The final configuration was then scored on 2015-2026. A first attempt crashed while building the calibration table, before showing any score.
- **The default is `mlb-runs-starters`, not the ensemble.** The ensemble was no better, and the simpler model is easier to explain.
- **Results are held until the date has passed.** Both games of a doubleheader see the same ratings, and a suspended game counts only from the day after it finishes.
- **Weights are plain JSON.** Nothing has to be unpickled, so loading a model cannot run hidden code.
- **Every franchise keeps one id.** Oakland's history is under `ATH`, for example. See `FRANCHISE` in `data.py`.

## Traps

- **The 2015-2026 seasons are no longer unseen.** Their scores are published. Choosing new ideas by those scores will make results look better than they are. Develop on 2005-2014, and treat 2027 as the next clean test.
- **The published log loss has a tolerance of 0.0002** in `--check`, because math libraries differ slightly between machines.
- **The 2024 file has a lowercase name** in the public copy of the data. `data.py` handles it.
- **Pushing to `main` publishes the website.** Use a branch and a pull request.

## Next steps, in order

1. **Ratings that update during the season.** Needs a source of daily results whose license allows this use. Retrosheet is not a daily feed. Do this before Opening Day 2027.
2. **A forward record.** Save each prediction before its game, score it after, and never delete one.
3. **Better starter ratings.** Retrosheet play-by-play files would separate starters from the bullpen.
4. **Lineups.** They are in the game logs but unused.
5. **A second question type,** such as runs scored, to try the `count` format on a real model.
