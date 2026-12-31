# 🧢 No Cap: live record

Predictions saved before each game, and scored after it.

## Men's college basketball, 2026-27

**109 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2026-12-31. Details: [cbb/summary.json](cbb/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|
| `cbb-home-rate` | 0.1.0 | baseline | No Cap | 109 | 0.6025 | 72.5% |
| `cbb-roster-ratings` | 0.1.0 | primary | No Cap | 109 | 0.3572 | 81.7% |
| `cbb-team-ratings` | 0.1.0 | deprecated | No Cap | 109 | 0.3603 | 81.7% |

## NBA, 2026-27

**19 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2026-12-31. Details: [nba/summary.json](nba/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|
| `nba-home-rate` | 0.1.0 | baseline | No Cap | 19 | 0.6466 | 73.7% |
| `nba-team-ratings` | 0.1.0 | primary | No Cap | 19 | 0.4413 | 79.0% |

## NFL, 2026-27

**0 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2026-12-31. Details: [nfl/summary.json](nfl/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|

Lower log loss is better, and it is the main measure. Compare models only on the same games: each `summary.json` has the baseline's score on each model's games, and the margin of error once there are 10 days of games. A few hundred games can still mislead.

## Rules

- Saved predictions are never edited. Each `.csv` file is one run, and this branch's history shows when it was added.
- For each game, the last prediction saved at least 15 minutes before the start counts.
- A game with no prediction in time counts as missed. It is never filled in later.
- A changed model gets a new version number and its own row.
- [How models become primary, and when they retire](https://github.com/hburgoyne/nocap-sports/blob/main/docs/model-status.md).
- With many models, one will look best by luck. Check the margin of error before you believe a ranking.
- Anyone can [add a college model](https://github.com/hburgoyne/nocap-sports/blob/main/docs/add-a-model.md).
- Only college games between two Division I teams count.
- Baseball predictions are saved without the starting pitchers, because we have no source that names them in time.

Code: [nocap-sports](https://github.com/hburgoyne/nocap-sports). Data provided by CollegeBasketballData.com. NBA results from BALLDONTLIE. NFL data from nflverse, CC BY 4.0.
