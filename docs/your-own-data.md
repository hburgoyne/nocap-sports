# Run our models on your own data

Our code and our models' outputs are open. The raw data we gather is not, partly because most of our sources do not let us pass it on. Bring your own results in one CSV file, and the same code will check them, test the model on them, and make predictions from them. If you only want a number to start from, [the API](https://nocap.tools/how-it-works/) is less work.

This covers the models that share one engine: `nba`, `nhl`, `cbb` (men's college basketball), and `cfb` (college football). [Other sports](#other-sports) are below.

## The file

One row for each game, played or not:

```csv
starts_at,home,away,home_points,away_points,neutral_site
2026-12-30T19:30:00-05:00,Boston Celtics,Miami Heat,112,104,false
2027-01-04T20:00:00-05:00,Miami Heat,Chicago Bulls,,,false
```

| Column | Needed | What goes in it |
|---|---|---|
| `starts_at` | Yes | Date, time, and time zone, in ISO 8601. If you know only the day, use noon Eastern |
| `home`, `away` | Yes | Team names, spelled the same way in every row and every season. At a neutral site, either order works |
| `home_points`, `away_points` | Yes | The final score, with overtime and shootouts. Leave both empty for a game not played yet |
| `home_conference`, `away_conference` | College only | Each team's conference that season. Give a football independent its own name here |
| `neutral_site` | No | `true` if neither team is at home. Empty means `false` |
| `postseason` | No | `true` for playoffs and tournaments. Empty means `false` |
| `home_shots`, `away_shots` | No | Shots on goal, hockey only. The NHL model uses them, and falls back to goals without them |

Seasons are worked out from the dates. Extra columns are ignored.

**How much history:** the test needs two seasons, and the ratings settle after about three. Ours go back to 2003 for the NBA.

**For college,** include only games between two teams in the top division, as our models do.

## Run it

```bash
pip install -e .
python scripts/own_data.py nba games.csv --ratings mine.json
```

It names the lines to fix if something is wrong. Then it prints, for each season, how many games and teams it read and how often home teams won. Check those first: a team with few games is usually a second spelling. Last comes the model's log loss on your games next to the baseline's. Lower is better.

Then predict:

```python
import json
from nocap.nba.predictor import predict_game

predict_game("Celtics", "Heat", ratings=json.load(open("mine.json")))
```

`nocap.nhl.predictor`, `nocap.cbb.predictor`, and `nocap.cfb.predictor` work the same way. The reply has the same format as the API's. Run the script again when you have new results.

## What will differ from our API

- **Your results,** if your data has other games, gaps, or errors.
- **NBA injuries.** Our API reads an injury list each morning. Here, name who is out with `home_out` and `away_out`.
- **College basketball rosters.** Our API knows who returned and who transferred. This file does not hold that, so expect it to be weakest in November.
- **Settings.** The model's settings and weights are ours, chosen on our data. Your test says whether they suit yours.

## Other sports

- **NFL and baseball** need no file. Their data is open, and our code downloads it: run `python scripts/league.py nfl --ratings ratings/` or `python scripts/backtest.py`.
- **Tennis** has no simple file yet. `read` in `nocap/tennis/data.py` shows the columns it needs.

Our own sources, with their terms, are in [data-sources.md](data-sources.md). Read the terms of yours before you store or share anything.
