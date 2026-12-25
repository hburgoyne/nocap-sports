# Agent guide

No Cap is an open library of sports probability models. This file tells you how to use it and how to work on it. If you are taking over development, read [HANDOFF.md](HANDOFF.md) next.

## What exists

Pre-game win probability for Major League Baseball, in four models:

| Model | Use it for |
|---|---|
| `mlb-runs-starters` | The default. Team quality plus both starting pitchers |
| `mlb-ensemble` | An example of combining models. Not more accurate than the default |
| `mlb-team-elo` | When you know only the two teams |
| `mlb-home-rate` | A baseline to compare with, not for real predictions |

There is no hosted API, no live data, and no model for other sports, player stats, or the postseason. Say so if a user asks for those.

## Use a model

As an MCP server, run from the root of this repo after `pip install -r requirements.txt`:

```json
{ "mcpServers": { "nocap-sports": { "command": "python", "args": ["-m", "nocap.server"], "cwd": "/path/to/nocap-sports" } } }
```

Some clients ignore `cwd`. If the server does not start, set the environment variable `PYTHONPATH` to the repo's path.

Or from Python:

```python
from nocap.mlb.predictor import find_starters, predict_game

find_starters("yamamoto")  # [{'id': 'yamay001', 'name': 'Yoshinobu Yamamoto'}]
predict_game("LAN", "SFN", "2027-04-01T19:10:00-07:00", home_starter="yamay001")
```

When you answer a user:

1. Read the model card. Check its `known_weaknesses` against the question.
2. Look up both starting pitchers and pass them in. If one is unknown, leave it out. Do not guess.
3. Report the probability, the model and version, and everything in `missing_inputs`.
4. The models do not know about injuries, lineups, or recent results. If you know something relevant, mention it separately. Do not quietly change the number.
5. Quote accuracy only from `results/` or a model card, and give the baseline's score beside it.

## Build on a model

- **Adapt:** add a rating to `Ratings` in `nocap/mlb/ratings.py`, list it in `MODELS` in `nocap/mlb/models.py`, and add its text to `scripts/backtest.py`.
- **Combine:** `combine([p1, p2])` in `nocap/mlb/models.py` averages probabilities on the log-odds scale.
- **Judge fairly:** develop on 2005-2014. The 2015-2026 scores are already public, so picking ideas by them is not a fair test.
- **Report back:** open an issue with what you changed, whether it helped, and what data was missing.

## Change this repo

- Run `pytest` before you commit. Run `python scripts/backtest.py --check` too if you touched data, ratings, models, or tests of accuracy.
- Never edit generated files by hand. `HANDOFF.md` lists them.
- Never use information from after a prediction's `as_of` time. `tests/test_mlb.py` checks this.
- Record the source and license of new data in `docs/data-sources.md` before using it.
- Work on a branch. `main` publishes the website.
- Update `HANDOFF.md` when the state of the project changes.

## Writing style

Describe this project in terms of accuracy, probabilities, and sports analysis. Use plain words, and state uncertainty and limits directly.
