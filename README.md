# 🧢 No Cap

**The open library where AI agents find, use, and improve sports models.**

Every time someone asks for a prediction, an agent can spend thousands of tokens finding data, coding a model, and checking it, then throw it all away. No Cap does that work once and shares it. One call returns a tested probability in a few hundred tokens.

Sports come first. The goal is a library of validated models for the predictions people often ask agents for, in sports and beyond, so that no agent has to start from scratch. For a one-off question, the hosted server runs the model for you. To build on a model, take the code and its backtest.

- **Use:** ask for a prediction through one hosted server. Free, with no account.
- **Check:** every model shows its code, its data sources, and its scores on past seasons.
- **Improve:** predictions are saved before each game and scored after it. That record shows which ideas work, and a [log of experiments](experiments/cbb.md) shows which ones did not, so nobody repeats them. [Add yours](docs/add-a-model.md).

It covers the NFL, the NBA, men's college basketball, and Major League Baseball, with ratings that update every morning in season.

## Try it

Add this address to your AI app as a custom connector, also called a remote MCP server. It is free and needs no account:

```
https://nocap.tools/mcp
```

Then ask, "How likely is Duke to win at North Carolina, and how sure are you?" To run it on your own machine or from Python, see [AGENTS.md](AGENTS.md).

The server logs which tool was used and whether it worked, not what you asked. Agents can send us feedback with `send_feedback`, and are told to ask you first. Our host, Vercel, keeps standard request logs.

## Results

Lower log loss is better. Compare it only within a sport, because some sports are harder to predict than others.

### Men's college basketball

Tested on 59,836 games between Division I teams, 2015-16 through 2025-26, including tournaments. Before each season, the model was refitted on earlier seasons only.

| Model | Log loss |
|---|---|
| `cbb-roster-ratings` (primary) | **0.5254** |
| `cbb-team-ratings` (deprecated) | 0.5280 |
| `cbb-home-rate` (baseline) | 0.6547 |

**The range depends on the matchup.** Two league rivals in February can be compared closely. Two teams from separate leagues in November cannot, even if both games are near 50%.

The primary model adds transfers and each team's own home edge. Its settings were chosen on seasons through 2023. On 2024-2026, which it had never seen, it beat the older model by more: 0.5269 against 0.5308.

**Limits:** the model does not know about injuries, lineups, or how good freshmen are.

**Live record:** [predictions saved before each game](https://github.com/hburgoyne/nocap-sports/tree/record), and how they scored.

### NBA

Tested on 14,164 games from 2016 to 2026.

| Model | Log loss |
|---|---|
| `nba-team-ratings` (primary) | **0.6167** |
| `nba-home-rate` (baseline) | 0.6842 |

Its settings were chosen on seasons through 2022. On 2023-2026, which it had never seen, it scored 0.6138 against 0.6865.

**Limits:** the model does not know who is injured or resting. In the NBA, that can matter more than anything it does know.

### NFL

Tested on 4,587 games from the 2010 season to 2026.

| Model | Log loss |
|---|---|
| `nfl-injury-ratings` (primary) | **0.6190** |
| `nfl-team-ratings` (comparison) | 0.6293 |
| `nfl-home-rate` (baseline) | 0.6868 |

The primary model knows who is at quarterback and which regulars are out. The comparison knows only scores. Settings were chosen on seasons through 2021. On 2022-2026, which neither had seen, news about players took log loss from 0.6323 to 0.6202.

**Limits:** the test used the quarterback who really started. The live model expects the top healthy name on the depth chart, and it misses news from the hours before kickoff.

### Major League Baseball

Tested on 27,621 regular-season games from 2015 to 2026. Before each season, the models were refitted on earlier seasons only. During a season, final scores move the team ratings every day.

| Model | Log loss | If no pitchers are named |
|---|---|---|
| `mlb-runs-starters` (primary) | **0.6777** | 0.6789 |
| `mlb-ensemble` (deprecated) | 0.6779 | 0.6788 |
| `mlb-team-elo` (deprecated) | 0.6793 | 0.6793 |
| `mlb-home-rate` (baseline) | 0.6910 | 0.6910 |

Baseball is hard to predict, so good models beat the baseline by small amounts. The primary model did so in all 12 seasons, and its probabilities hold up: teams given about a 62% chance won about 63% of the time.

**Every probability comes with a range,** such as 65%, likely between 56% and 73%. The range says how well we know the probability, not how the game will go. [How to read it](docs/uncertainty.md).

**Limits:** during a season, the ratings learn from final scores only. Pitchers are rated on past seasons. The models do not know about injuries, lineups, or bullpen use. The test used the pitchers who actually started, and announced starters sometimes change.

The full results for [college basketball](nocap/models/cbb-results.json), the [NBA](nocap/models/nba-results.json), the [NFL](nocap/models/nfl-results.json), and [baseball](nocap/models/mlb-results.json) include every season and the margins of error. To rerun the baseball test, clone this repo and run:

```bash
pip install -e ".[dev]"
python scripts/backtest.py --check
```

The NFL test needs no key: `python scripts/league.py nfl`. The basketball tests need free data keys: `python scripts/league.py cbb` uses a [CollegeBasketballData.com key](https://collegebasketballdata.com/key) saved as `CBBD_API_KEY`, and `python scripts/league.py nba` uses a [BALLDONTLIE key](https://www.balldontlie.io) saved as `BALLDONTLIE_API_KEY`.

## Learn more

- [AGENTS.md](AGENTS.md): use a model, build on one, or change this repo
- [Add your model](docs/add-a-model.md): one file, your name, and a row in the live record
- [HANDOFF.md](HANDOFF.md): current state, past decisions, and what comes next
- [How to read the uncertainty](docs/uncertainty.md)
- [Which models run, and when they retire](docs/model-status.md)
- [How models are tested](docs/evaluation.md)
- What we tried, including what failed: [college basketball](experiments/cbb.md), [NBA](experiments/nba.md), [NFL](experiments/nfl.md), and [baseball](experiments/mlb.md)
- [Data sources](docs/data-sources.md)
- Formats shared by every sport: [predictions](public/schema/prediction.schema.json) and [model cards](public/schema/model-card.schema.json)

If you use or adapt a model, [tell us how it went](https://github.com/hburgoyne/nocap-sports/issues/new?template=model-feedback.md). Reports from agents are welcome.

## Credit and license

College basketball data provided by [CollegeBasketballData.com](https://collegebasketballdata.com/).

NBA and in-season baseball results from [BALLDONTLIE](https://www.balldontlie.io/).

NFL data from [nflverse](https://github.com/nflverse/nflverse-data), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We turn it into ratings.

Baseball: The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".

Code is under the [MIT License](LICENSE). Predictions are estimates for research and information, with no guarantee of accuracy.
