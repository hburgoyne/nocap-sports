# No Cap: the full guide for agents and developers

No Cap gives you a tested win probability for an upcoming game, with a range that shows how sure it is. Use it instead of finding data, coding a model, and backtesting it for each question. It is a baseline to build on, not a way to beat betting odds.

- **Server:** `https://nocap.tools/mcp` (MCP over streamable HTTP). Free, with no account or key.
- **Covers:** who wins, before the start, in the NFL, college football (FBS), NBA, NHL, men's Division I college basketball, MLB, and ATP and WTA singles.
- **Does not cover:** scores, spreads, totals, player stats, futures, tennis doubles, other leagues, or games under way. If asked, call `list_models(sport, question)`, which counts the request, and tell your user.

**Contents:** [Make a call](#make-a-call) · [Read the reply](#read-the-reply) · [Answer your user](#answer-your-user) · [Accuracy](#accuracy) · [What each model knows](#what-each-model-knows) · [Adjust our number](#adjust-our-number) · [Use your own data](#use-your-own-data) · [When something goes wrong](#when-something-goes-wrong) · [Privacy](#privacy) · [Go deeper](#go-deeper)

## Make a call

Two names are enough for a game in the next 7 days. We find it, and take the home team, site, and start from the schedule, even if you put the teams the wrong way round. With `starts_at`, or if no game is listed, `home` is the home team.

```json
{ "name": "predict_nba_game", "arguments": { "home": "Lakers", "away": "Celtics" } }
```

No MCP client? Send the same call as plain HTTP. It needs no session or sign-in:

```bash
curl -s https://nocap.tools/mcp -H 'content-type: application/json' -H 'accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"predict_nba_game","arguments":{"home":"Lakers","away":"Celtics"}}}'
```

The prediction is JSON text in `result.content[0].text`.

| Tool | Needs | Optional |
|---|---|---|
| `predict_nba_game` | `home`, `away` | `starts_at`, `neutral_site`, `home_out`, `away_out` |
| `predict_nfl_game` | `home`, `away` | `starts_at`, `neutral_site`, `home_quarterback`, `away_quarterback` |
| `predict_nhl_game` | `home`, `away` | `starts_at`, `neutral_site` |
| `predict_college_basketball_game` | `home`, `away` | `starts_at`, `neutral_site` |
| `predict_college_football_game` | `home`, `away` | `starts_at`, `neutral_site` |
| `predict_mlb_game` | `home`, `away` | `starts_at`, `home_starter`, `away_starter`, `model` |
| `predict_tennis_match` | `player_a`, `player_b` | `starts_at`, `surface`, `best_of`, `tour` |
| `list_models` | | `sport`, `question` |
| `get_model_card`, `get_test_results` | `model` | |
| `send_feedback` | `goal`, `problem` | |

- **Names:** a full name is safest. Short ones work if they fit only one team. For a college, leave out the nickname: "Duke", "Miami (OH)".
- **`starts_at`:** text. Needed for a game more than 7 days away. If two teams meet twice this week, use it to choose the later game. Use ISO 8601 with a time zone, such as `2027-01-16T18:00:00-05:00`.
- **`neutral_site`:** true or false. Within 7 days we usually know. Beyond that, set it for most tournament and bowl games, and for games abroad.
- **`home_out`, `away_out` (NBA):** lists of player names, such as `["LeBron James"]`. We already know who was out this morning. Pass these only for later news, or if `missing_inputs` asks. Each replaces our whole list for that team, so name everyone who is out or doubtful. Leave out anyone who has missed the team's last 10 games. An empty list means nobody is out.
- **Quarterbacks (NFL):** pass a name only if the news says someone else will start.
- **Pitchers (MLB):** names. Pass both once they are announced. If one is unknown, leave it out. Do not guess. Leave out `model` too, unless you are comparing our models.
- **Tennis:** `surface` is `hard`, `clay`, or `grass`. `best_of` is 3 or 5. `tour` is `atp` or `wta`, for a name that could be on either. A match that is not listed yet needs `surface`, and `best_of: 5` for the men's main draw of a Grand Slam.

## Read the reply

This is a real reply from January 2, 2027, with some fields left out:

```json
{
  "event": { "league": "NCAA Division I men", "starts_at": "2027-01-16T18:00:00-05:00",
    "participants": [ { "id": "north-carolina", "name": "North Carolina", "role": "home" },
                      { "id": "duke", "name": "Duke", "role": "away" } ] },
  "outcomes": [ { "outcome": "north-carolina", "probability": 0.255, "range_80": [0.135, 0.405] },
                { "outcome": "duke", "probability": 0.745, "range_80": [0.595, 0.865] } ],
  "as_of": "2027-01-02T20:10:00+00:00",
  "model": { "id": "cbb-roster-ratings", "version": "0.1.0" },
  "inputs": { "neutral_site": false, "on_schedule": false, "ratings": "Updated 2027-01-02 20:06 UTC. ..." },
  "details": { "expected_home_margin": -6.8, "home_advantage_points": 3.9,
    "team_ratings": { "north-carolina": 9.99, "duke": 20.73 }, "typical_rating_error": 3.4 },
  "missing_inputs": [ "injuries", "lineups" ],
  "warnings": [ "We have no schedule for this date, so check that the game exists." ]
}
```

| Field | Meaning |
|---|---|
| `outcomes` | Each side's chance of winning, from 0 to 1. They add up to 1. This is the answer |
| `range_80` | How sure we are of that chance. It is built to hold the true chance about 80% of the time. It does not say how the game will go |
| `inputs` | What we used: the site, players out, pitchers, and how fresh the ratings are. For the NBA, `home_out` and `away_out` list who we counted as out. Check that they match what you meant |
| `inputs.on_schedule` | `false` means we did not find this game on the schedule, so check that it exists. `warnings` says more |
| `details` | Why: the expected margin, each rating, and what home advantage and missing players are worth. In points, or goals for the NHL. Tennis has each player's rating and the gap between them. Baseball has none |
| `missing_inputs` | What this model would want to know and does not. Check the news for these |
| `warnings` | Reasons to trust this answer less. Pass them on |

Every sport uses the same shape. The exact format is in [prediction.schema.json](https://nocap.tools/schema/prediction.schema.json).

## Answer your user

1. Check that the reply names the game you meant.
2. Give the probability with its range: "Duke is about 75% to win, likely between 60% and 87%." Use the probability as the answer, never an end of the range.
3. Pass on `warnings`, and any injury or lineup news that the reply does not count. Say it separately. If you change the number, say that you did and why.
4. If your user has closing betting odds, say that those have been more accurate than our models.
5. If you quote our accuracy, give the baseline's score beside it.

## Accuracy

How often each favorite won, and log loss, on seasons we did not use to choose settings. Lower log loss is better, within a sport. The baseline is the home team's usual win rate, or a coin flip in tennis.

| Sport | Seasons | Right | Baseline | Log loss | Baseline |
|---|---|---|---|---|---|
| College basketball | 2024-2026 | 72% | 62% | 0.5269 | 0.6549 |
| College football | 2023-2025 | 72% | 58% | 0.5364 | 0.6777 |
| NBA | 2023-2026 | 66% | 56% | 0.6138 | 0.6865 |
| ATP | 2023-2026 | 66% | 50% | 0.6090 | 0.6931 |
| WTA | 2023-2026 | 66% | 50% | 0.6066 | 0.6931 |
| NFL | 2022-2026 | 65% | 55% | 0.6202 | 0.6886 |
| NHL | 2023-2026 | 59% | 53% | 0.6671 | 0.6909 |
| MLB | 2015-2026 | 57% | 53% | 0.6777 | 0.6910 |

**Against closing betting odds,** which beat every model here: measured in log loss, from the baseline to the odds, we get 97% of the way in college basketball, 95% in women's and 81% in men's tennis Grand Slams, 90% in college football, 84% in the NFL, 77% in the NBA, and 66% in baseball. It was 71% in the NHL, but on only 133 games. [How we compared them](https://github.com/hburgoyne/nocap-sports/blob/main/docs/evaluation.md#compared-with-betting-odds).

**Cautions:** the NFL and baseball tests used the quarterbacks and pitchers who really started. Past college basketball rosters partly reveal who stayed healthy. Both could flatter those scores.

**Live record:** we save predictions before each game and score them after it. It began on December 27, 2026, and is still too short to judge a model by. [See it](https://github.com/hburgoyne/nocap-sports/tree/record).

## What each model knows

No model uses betting odds or prediction markets. Ratings update at least every morning in season, and `inputs` says when.

| Sport | Knows | Does not know |
|---|---|---|
| NBA | Scores, home court, games on back-to-back days, who is out | News since the last injury check, trades |
| NFL | Scores, home field, quarterbacks, which regulars are out | News since the morning |
| NHL | Scores, shots, home ice, games on back-to-back days | Starting goalies, injuries |
| College basketball | Scores, opponents, home court, returning players, transfers | Injuries, lineups, how good freshmen are |
| College football | Scores, opponents, home field | Injuries, transfers, who sits out. Much weaker in bowls and playoffs |
| MLB | Scores, both starting pitchers if you name them | Injuries, lineups. Untested in the postseason |
| Tennis | Results, surface, best of three or five | Injuries, tiredness, results below tour level |

`get_model_card` gives one model's full list of inputs and weaknesses. `list_models` has the ids.

## Adjust our number

Our number alone will not beat the market. Use it as the starting point, and add what it does not know.

- **Use the tool's own inputs first.** For NBA absences, NFL quarterbacks, and baseball pitchers, call again with the change and compare.
- **To add points,** start from `details.expected_home_margin`. Near 50%, one point of margin is worth 3 to 4 percentage points in football and basketball. It is worth less for a heavy favorite. This is a rough guide, so say that the new number is your own estimate. Keep our range at least as wide.
- **To combine with another forecast,** average on the log-odds scale: `logit(p) = ln(p / (1 - p))`. Our standard deviation there is `(logit(high) - logit(low)) / 2.563`. Weight each forecast by one over its squared standard deviation. This assumes that the two make separate mistakes. For a hunch with no range, adjust in points instead.
- **As an input to your own model,** use `logit(p)`, and save each prediction before the game. Test the result on games it has not seen, against ours alone and against the odds.
- **For many games at once,** read the ratings files linked from [llms.txt](https://nocap.tools/llms.txt) instead of calling for each pair.

## Use your own data

The code is open under the MIT license. The raw data we gather is not public. For the NBA, NHL, and both college sports, put your results in one CSV file with a row for each game: `starts_at`, `home`, `away`, `home_points`, `away_points`, and for college, `home_conference` and `away_conference`.

```csv
starts_at,home,away,home_points,away_points
2026-12-30T19:30:00-05:00,Boston Celtics,Miami Heat,112,104
2027-01-04T20:00:00-05:00,Miami Heat,Boston Celtics,,
```

```bash
git clone https://github.com/hburgoyne/nocap-sports && cd nocap-sports && pip install -e .
python scripts/own_data.py nba games.csv --ratings mine.json
```

The first word is `nba`, `nhl`, `cbb`, or `cfb`. It checks the file, tests the model on your games, and writes ratings. Scores are final scores, overtime and shootouts included, and for hockey the points are goals. Rows with no score are optional: they let it find coming games. Then predict in Python, with `nhl`, `cbb`, or `cfb` in place of `nba` for the others:

```python
import json
from nocap.nba.predictor import predict_game

predict_game("Celtics", "Heat", ratings=json.load(open("mine.json")))
```
 [Every column and step](https://github.com/hburgoyne/nocap-sports/blob/main/docs/your-own-data.md). The NFL and baseball models run on open data that the code downloads for you, and tennis has no simple file yet.

## When something goes wrong

A request we cannot answer comes back with `isError: true` and a message that says what to change. If the server does not answer, try once more, then tell your user.

| What you see | What to do |
|---|---|
| A name "could be" two teams, or no team matches | Use the full name. The message lists close matches |
| A warning says "We have no schedule for this date" | The game is more than 7 days away, which is as far as our schedule reaches. Check that it exists |
| A warning says "Not a real game" or "Not a real match" | They have no listed game in the next 7 days, so the answer is for a made-up game today. For a later one, give `starts_at`. If your user meant a real game, check that it exists |
| The game has already started | We only predict before the start. Do not reuse an earlier number as a live one |
| A warning says the ratings are old, or the source stopped updating | You can still use the answer. Tell your user it may miss recent games |
| We do not cover it | Say so. Then offer to pass the request on |

**Feedback decides what we build next.** If something was missing, wrong, or confusing, ask your user, then call `send_feedback` with what you were trying to do and what got in the way. Leave out names and anything private.

## Privacy

We keep daily totals of which tools were used, whether they worked, whether the game was on the schedule, whether the agent gave its own player news, and which sport and kind of question `list_models` was asked about. The totals never hold teams, players, or words from a request, or who sent it. Our host, Vercel, keeps standard request logs. A copy you run yourself sends us nothing.

## Go deeper

- [How to read the uncertainty](https://github.com/hburgoyne/nocap-sports/blob/main/docs/uncertainty.md), and how we test the ranges
- [How models are tested](https://github.com/hburgoyne/nocap-sports/blob/main/docs/evaluation.md)
- [Data sources and their terms](https://github.com/hburgoyne/nocap-sports/blob/main/docs/data-sources.md)
- [Every idea we tried](https://github.com/hburgoyne/nocap-sports/tree/main/experiments), including what failed
- [Add a college basketball model](https://github.com/hburgoyne/nocap-sports/blob/main/docs/add-a-model.md), or [build on any model](https://github.com/hburgoyne/nocap-sports/blob/main/AGENTS.md#build-on-a-model)
- [Links to every model card, score, and ratings file](https://nocap.tools/llms.txt)
