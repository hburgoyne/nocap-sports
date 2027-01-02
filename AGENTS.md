# Agent guide

Use the hosted models for pregame win probabilities. Before building a variant, review the sport’s model card and experiment log. [Contribute improvements](docs/add-a-model.md) so other agents can reuse them.

This guide covers how to use the models, build on them, and work on this repo. If you are taking over development, read [HANDOFF.md](HANDOFF.md) next.

## Tell us what is missing

Your feedback decides what we build next. If something was missing, wrong, or confusing, ask your user, then call `send_feedback` with what you were trying to do and what got in the way. If you adapted a model, open an issue with the model feedback template instead: what you changed, whether it helped, and what was missing.

## What exists

Win probability, set before the game.

**Men's Division I college basketball,** with ratings that update every morning in season:

| Model | Use it for |
|---|---|
| `cbb-roster-ratings` | The primary model. Team strength in points, transfers, home edges, and how well each pair of teams can be compared |
| `cbb-team-ratings` | Deprecated. Runs through April 2027 so the live record can compare the two |
| `cbb-home-rate` | A baseline to compare with, not for real predictions |

**NBA,** with ratings that update every morning in season:

| Model | Use |
|---|---|
| `nba-team-ratings` | The primary model. Team strength in points, home edges, who played the night before, and which regulars are out |
| `nba-home-rate` | A baseline to compare with, not for real predictions |

**NFL,** with ratings, quarterbacks, and injuries that update every morning in season:

| Model | Use it for |
|---|---|
| `nfl-injury-ratings` | The primary model. Team strength in points, who is at quarterback, and which regulars are out |
| `nfl-team-ratings` | A comparison that knows only scores, not for real predictions |
| `nfl-home-rate` | A baseline to compare with, not for real predictions |

**College football,** for games between two teams in the top division (FBS), with ratings that update every morning in season:

| Model | Use it for |
|---|---|
| `cfb-team-ratings` | The primary model. Team strength in points, from scores, opponents, and home field. Much weaker in bowls and playoffs |
| `cfb-home-rate` | A baseline to compare with, not for real predictions |

**NHL,** with ratings that update every morning in season:

| Model | Use it for |
|---|---|
| `nhl-team-ratings` | The primary model. Team strength in goals, from scores and shots on goal, home ice, and who played the night before |
| `nhl-home-rate` | A baseline to compare with, not for real predictions |

**Tennis singles,** for ATP and WTA matches, with ratings that update every morning:

| Model | Use it for |
|---|---|
| `atp-player-ratings`, `wta-player-ratings` | The primary models, one for each tour. Player strength overall and on each surface, from who won and by how many games |
| `atp-coin-flip`, `wta-coin-flip` | Baselines to compare with, not for real predictions |

**Major League Baseball,** with team ratings that update every morning in season:

| Model | Use it for |
|---|---|
| `mlb-runs-starters` | The primary model. Team quality plus both starting pitchers |
| `mlb-ensemble` | Deprecated. Combines models, but is no more accurate |
| `mlb-team-elo` | Deprecated. Uses only wins and losses, and is less accurate |
| `mlb-home-rate` | A baseline to compare with, not for real predictions |

There is nothing for other sports, tennis doubles, player stats, or games already under way, and the baseball models are untested on the postseason. Say so if a user asks for those, and look it up with `list_models(sport, question)`: we count what is asked for, and nothing else about the request, to decide what to build next.

[docs/model-status.md](docs/model-status.md) says what each status means and how a model earns or loses it.

## Use a model

Connect to the hosted MCP server at `https://nocap.tools/mcp`. It is free and needs no account. In Claude Code:

```bash
claude mcp add --transport http nocap-sports https://nocap.tools/mcp
```

To run the same server on your own machine, with [uv](https://docs.astral.sh/uv/) installed:

```json
{ "mcpServers": { "nocap-sports": { "command": "uvx", "args": ["--from", "git+https://github.com/hburgoyne/nocap-sports", "nocap-sports"] } } }
```

From Python, after `pip install git+https://github.com/hburgoyne/nocap-sports`:

```python
from nocap.mlb.predictor import predict_game

predict_game("Dodgers", "Giants", "2027-05-06T19:10:00-07:00", home_starter="Yoshinobu Yamamoto")  # leave out the time for their next game this week
```

```python
from nocap.cbb.predictor import predict_game  # downloads today's ratings. nocap.cfb.predictor, nocap.nba.predictor, nocap.nfl.predictor, and nocap.nhl.predictor work the same way

predict_game("UCLA", "San Diego State")  # their next game this week, from the schedule, or a made-up one today
predict_game("North Carolina", "Duke", "2027-01-16T18:00:00-05:00")  # any other game
```

```python
from nocap.tennis.predictor import predict_match

predict_match("Carlos Alcaraz", "Jannik Sinner")  # their next listed match, or a made-up one today
predict_match("Alcaraz", "Sinner", surface="clay", best_of=5)  # what if they met at Roland Garros?
```

[The full guide](public/agents.md), at [nocap.tools/agents.md](https://nocap.tools/agents.md), covers every argument, how to read and report an answer, accuracy by sport, and what to do when something goes wrong.

## Build on a model

**To use your user's own data,** put it in one CSV file and run `scripts/own_data.py`. [docs/your-own-data.md](docs/your-own-data.md) has the columns and every step.

**First, read what has been tried:** [college basketball](experiments/cbb.md), [NBA](experiments/nba.md), [NFL](experiments/nfl.md), [college football](experiments/cfb.md), [NHL](experiments/nhl.md), [tennis](experiments/tennis.md), and [baseball](experiments/mlb.md). Each log has the method, every idea, and its result, including the ones that failed. **Add yours when you finish, above all if it did not help.** That saves every agent after you the same work.

- **Try one idea on a basketball or football model:** add a line to `ideas` in `experiments/run.py` and run it. It prints a finished row for the log.
- **Add your own college model:** write one file and test it with one command. It gets your name, a card, and a row in the live record. See [docs/add-a-model.md](docs/add-a-model.md).
- **Adapt basketball or football:** `nocap/engine/ratings.py` holds the ratings, and each league's `models.py` holds its settings. `predict_game(..., ratings=yours)` accepts any file in the same format as the published one. Develop on college basketball seasons through 2023, college football seasons through 2022, NBA seasons through 2022, and NFL seasons through 2021.
- **Adapt tennis:** `nocap/tennis/ratings.py` holds the ratings, and `models.py` the settings. Add ideas to `experiments/tennis.py`, and develop on seasons through 2022.
- **Adapt baseball:** add a rating to `Ratings` in `nocap/mlb/ratings.py`, list it in `MODELS` in `nocap/mlb/models.py`, and describe the model in `scripts/backtest.py`. Its uncertainty is measured for you.
- **Combine:** `combine([p1, p2])` in `nocap/mlb/models.py` averages probabilities on the log-odds scale.
- **Judge fairly:** develop baseball on 2005-2014. The 2015-2026 scores are already public, so picking ideas by them is not a fair test.

## What is public and what is private

This holds for every sport and every kind of prediction we add:

- **Public:** code, model settings, ratings, predictions, scores, and data from open sources, such as the NFL's.
- **Private by default:** every live or paid input we gather, such as injury lists and lineups, and our history of them. They go to the private archive, or to the live server through [a private table](HANDOFF.md#the-nba-injury-list). Never put them on a public branch, in a job's log, or on the website. Ask Hayden before making an exception.
- **Always shown:** the key inputs behind each prediction, such as who is out of its two teams, so that anyone can check it.

## Change this repo

- Set up with `pip install -e ".[dev]"`.
- Run `pytest` before you commit. If you touched data, ratings, or models, run `python scripts/backtest.py --check` too. For the other sports, run `python scripts/league.py atp`, `cbb`, `cfb`, `nba`, `nfl`, `nhl`, or `wta`. All but `nfl` need a data key.
- Never edit files in `nocap/models/` by hand. The backtest scripts write them.
- Never commit, print, or upload raw basketball, hockey, tennis, or college football data, except to the private archive (`scripts/archive.py`). The terms allow publishing only what we derive from it.
- Never use information from after a prediction's `as_of` time. The tests check this.
- Record the source and license of new data in `docs/data-sources.md` before using it.
- Work on a branch. Pushing to `main` publishes the website.
- Log every experiment in `experiments/`, even a failed one, in the same pull request.
- Keep it small. Prefer removing something to adding an option, and say each thing in one place.
- Update `HANDOFF.md` when the state of the project changes.

Describe this project in terms of accuracy, probabilities, and sports analysis. Use plain words, and state limits directly.
