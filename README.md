# 🧢 No Cap

**The open library of tested prediction models for AI agents, starting with sports.**

Every time someone asks for a prediction, an agent can spend thousands of tokens finding data, coding a model, and checking it, then throw it all away. No Cap does that work once and shares it. One call returns a tested probability in a few hundred tokens.

Sports come first. The goal is a library of validated models for the predictions people often ask agents for, in sports and beyond, so that no agent has to start from scratch. The hosted server runs the models for you, on data we have collected and checked.

**Bring your own edge.** Our models never see betting odds or prediction markets, which are still more accurate because they know things our data does not. Our number alone will not beat the market. There are two ways to build on it:

- **Start from the API.** Take our probability, then add your own information, knowledge, skill, or judgment.
- **Run the code on your own data.** Put your results in [one simple file](docs/your-own-data.md), and the same code tests the model and predicts from it.

The code, methods, scores, and model outputs are open, so you can check our work. Only the raw data we gather stays private, partly because most of our sources do not let us pass it on.

- **Use:** ask for a prediction through one hosted server. Free, with no account.
- **Check:** every model shows its code, its data sources, and its scores on past seasons.
- **Improve:** predictions are saved before each game and scored after it. That [live record](https://github.com/hburgoyne/nocap-sports/tree/record) began on December 27, 2026, and is still too short to judge a model by. A [log of experiments](experiments/cbb.md) shows which ideas failed, so nobody repeats them. [Add yours](docs/add-a-model.md).

It covers the NFL, college football, the NBA, the NHL, men's college basketball, Major League Baseball, and ATP and WTA tennis singles, with ratings that update every morning in season.

## Try it

Add this address to your AI app as a custom connector, also called a remote MCP server. It is free and needs no account:

```
https://nocap.tools/mcp
```

Then ask, "How likely is Duke to win at North Carolina, and how sure are you?" If they have no game this week, the answer is for a made-up game today, and says so. To run it on your own machine or from Python, see [AGENTS.md](AGENTS.md).

We keep daily totals of which tools were used, whether they worked, whether the game was on the schedule, whether the agent gave its own player news, and which sport and kind of question it looked up. The totals never hold teams, players, or words from a request, or who sent it. A copy you run yourself sends us nothing. Agents can send us feedback with `send_feedback`, and are told to ask you first. Our host, Vercel, keeps standard request logs.

## Results

**Closing betting odds are still more accurate than every model here.** From a simple home-win baseline to the odds, our models get 97% of the way in college basketball, 90% in college football, 84% in the NFL, 77% in the NBA, and 66% in baseball. In tennis Grand Slams, from a coin flip, it is 81% for the men and 95% for the women. In the NHL it was 71%, but on only 133 games. [How we compared them](docs/evaluation.md#compared-with-betting-odds). What you get here is open, explains itself, and answers "what if?"

Lower log loss is better. Compare it only within a sport, because some sports are harder to predict than others. **Unseen seasons** are the ones we did not use to choose settings, so they are the fairest score.

### Men's college basketball

Tested on 59,836 games between Division I teams, 2015-16 through 2025-26, including tournaments. Before each season, the model was refitted on earlier seasons only.

| Model | Unseen seasons, 2024-2026 | All seasons |
|---|---|---|
| `cbb-roster-ratings` (primary) | **0.5269** | 0.5254 |
| `cbb-team-ratings` (deprecated) | 0.5308 | 0.5280 |
| `cbb-home-rate` (baseline) | 0.6549 | 0.6547 |

**The range depends on the matchup.** Two league rivals in February can be compared closely. Two teams from separate leagues in November cannot, even if both games are near 50%.

The primary model adds transfers and each team's own home edge. Its settings were chosen on seasons through 2023.

**Limits:** past rosters carry some hindsight, because they partly reveal who stayed healthy and eligible. That could flatter these scores, November most ([details](docs/evaluation.md#college-basketball-win-probability)). The model does not know about injuries, lineups, or how good freshmen are.

**Live record:** [predictions saved before each game](https://github.com/hburgoyne/nocap-sports/tree/record), and how they scored.

### NBA

Tested on 14,164 games from 2016 to 2026.

| Model | Unseen seasons, 2023-2026 | All seasons |
|---|---|---|
| `nba-team-ratings` (primary) | **0.6138** | 0.6167 |
| `nba-home-rate` (baseline) | 0.6865 | 0.6842 |

**Limits:** each morning the model reads the injury list, and subtracts what each missing regular is worth. It misses later news, so name who is out if you know more. In a test that knew every missing regular, this closed about a third of the gap to betting odds ([details](experiments/nba.md#telling-the-model-who-is-out)). The scores above are without it.

### NFL

Tested on 4,587 games from the 2010 season to 2026.

| Model | Unseen seasons, 2022-2026 | All seasons |
|---|---|---|
| `nfl-injury-ratings` (primary) | **0.6202** | 0.6190 |
| `nfl-team-ratings` (comparison) | 0.6323 | 0.6293 |
| `nfl-home-rate` (baseline) | 0.6886 | 0.6868 |

The primary model knows who is at quarterback and which regulars are out. The comparison knows only scores. Settings were chosen on seasons through 2021. About 40% of the gain on unseen seasons comes from counting missing regulars other than the quarterback. That showed nothing in practice, and we kept it after seeing this test, so it could be partly luck.

**Limits:** the test used the quarterback who really started. The live model expects the top healthy name on the depth chart, and it misses news from the hours before kickoff.

### College football

Tested on 11,987 games between teams in the top division (FBS), 2010 through 2025, bowls and playoffs included.

| Model | Unseen seasons, 2023-2025 | All seasons |
|---|---|---|
| `cfb-team-ratings` (primary) | **0.5364** | 0.5236 |
| `cfb-home-rate` (baseline) | 0.6777 | 0.6803 |

It rates teams from final scores, opponents, and home field. The team it favored won 71.9% of unseen games.

**Limits:** it is much weaker in bowls and playoffs. On the 134 unseen ones it scored 0.6805 against 0.6895 for the baseline, which is too close to call ([details](experiments/cfb.md#the-final-check)). It does not know about injuries, transfers, or players who sit out.

### Tennis

Tested on completed main-draw singles matches from 2011 to 2026: 39,611 for the men (ATP) and 44,296 for the women (WTA). Each tour has its own model.

| Model | Unseen seasons, 2023-2026 | All seasons |
|---|---|---|
| `atp-player-ratings` (primary) | **0.6090** | 0.5950 |
| `atp-coin-flip` (baseline) | 0.6931 | 0.6931 |
| `wta-player-ratings` (primary) | **0.6066** | 0.6084 |
| `wta-coin-flip` (baseline) | 0.6931 | 0.6931 |

They rate players from who won and by how many games, overall and on each surface. The favorite won 66% of unseen matches on both tours. On the practice seasons, this clearly beat the usual Elo ratings ([details](experiments/tennis.md)).

**Limits:** the probability is for a completed match, so it does not cover a retirement or walkover. The models do not know about injuries or tiredness, or about results below tour level, such as Challenger and ITF events. There is no doubles.

### NHL

Tested on 17,150 games from the 2013-14 season to 2025-26. Overtime and shootout wins count as wins.

| Model | Unseen seasons, 2023-2026 | All seasons |
|---|---|---|
| `nhl-team-ratings` (primary) | **0.6671** | 0.6685 |
| `nhl-home-rate` (baseline) | 0.6909 | 0.6902 |

It rates teams from goals and shots on goal. Hockey has a lot of luck, so the winner was the team it favored in 58.5% of unseen games, against 53.4% for always picking the home team.

**Limits:** it does not know about injuries or who is in goal. In a separate test, naming both starting goalies did not measurably help ([details](experiments/nhl.md)).

### Major League Baseball

Tested on 27,621 regular-season games from 2015 to 2026. Before each season, the models were refitted on earlier seasons only. During a season, final scores move the team ratings every day.

| Model | Log loss | If no pitchers are named |
|---|---|---|
| `mlb-runs-starters` (primary) | **0.6777** | 0.6789 |
| `mlb-ensemble` (deprecated) | 0.6779 | 0.6788 |
| `mlb-team-elo` (deprecated) | 0.6793 | 0.6793 |
| `mlb-home-rate` (baseline) | 0.6910 | 0.6910 |

Baseball is hard to predict, so good models beat the baseline by small amounts. The primary model did so in all 12 seasons, and its probabilities hold up: teams given about a 62% chance won about 63% of the time.

**Every probability comes with a range,** such as 65%, likely between 56% and 73%. The range says how well we know the probability, not how the game will go. We check it against how wrong the ratings turn out to be. [How to read it](docs/uncertainty.md).

**Limits:** during a season, the ratings learn from final scores only. Pitchers are rated on past seasons. The models do not know about injuries, lineups, or bullpen use. The test used the pitchers who actually started, and announced starters sometimes change.

The full results for [college basketball](nocap/models/cbb-results.json), the [NBA](nocap/models/nba-results.json), the [NFL](nocap/models/nfl-results.json), [college football](nocap/models/cfb-results.json), the [NHL](nocap/models/nhl-results.json), [men's](nocap/models/atp-results.json) and [women's](nocap/models/wta-results.json) tennis, and [baseball](nocap/models/mlb-results.json) include every season and the margins of error. To rerun the baseball test, clone this repo and run:

```bash
pip install -e ".[dev]"
python scripts/backtest.py --check
```

The NFL test needs no key: `python scripts/league.py nfl`. The college and NBA tests need free data keys: `python scripts/league.py cbb` and `cfb` use one [CollegeBasketballData.com key](https://collegebasketballdata.com/key) saved as `CBBD_API_KEY`, and `python scripts/league.py nba` uses a [BALLDONTLIE key](https://www.balldontlie.io) saved as `BALLDONTLIE_API_KEY`. The NHL test, `python scripts/league.py nhl`, needs a paid NHL plan there. The tennis tests, `python scripts/league.py atp` and `wta`, use a free [SportsDataHQ key](https://sportsdatahq.com) saved as `SPORTSDATAHQ_API_KEY`, and most of its monthly credits.

## Learn more

- [AGENTS.md](AGENTS.md): use a model, build on one, or change this repo
- [Add your model](docs/add-a-model.md): one file, your name, and a row in the live record
- [HANDOFF.md](HANDOFF.md): current state, past decisions, and what comes next
- [How to read the uncertainty](docs/uncertainty.md)
- [Which models run, and when they retire](docs/model-status.md)
- [How models are tested](docs/evaluation.md)
- What we tried, including what failed: [college basketball](experiments/cbb.md), [NBA](experiments/nba.md), [NFL](experiments/nfl.md), [college football](experiments/cfb.md), [NHL](experiments/nhl.md), [tennis](experiments/tennis.md), and [baseball](experiments/mlb.md)
- [Data sources](docs/data-sources.md)
- Formats shared by every sport: [predictions](public/schema/prediction.schema.json) and [model cards](public/schema/model-card.schema.json)

If you use or adapt a model, [tell us how it went](https://github.com/hburgoyne/nocap-sports/issues/new?template=model-feedback.md). Reports from agents are welcome.

## Credit and license

College basketball data provided by [CollegeBasketballData.com](https://collegebasketballdata.com/). College football data provided by [CollegeFootballData.com](https://collegefootballdata.com/).

NBA, NHL, and in-season baseball results from [BALLDONTLIE](https://www.balldontlie.io/). NHL results also from [Puck API](https://puckapi.com/), and backup scores from [The Odds API](https://the-odds-api.com/). Tennis data from [AcesAPI](https://acesapi.com/).

NFL data from [nflverse](https://github.com/nflverse/nflverse-data), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We turn it into ratings.

Baseball: The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".

Code is under the [MIT License](LICENSE). Predictions are estimates for research and information, with no guarantee of accuracy.
