# 🧢 No Cap: live record

Predictions saved before each game, and scored after it.

## Men's college basketball, 2026-27

**66 games scored, 0 missed.** Updated 2026-12-30. Details: [cbb/summary.json](cbb/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|
| `cbb-home-rate` | 0.1.0 | baseline | No Cap | 66 | 0.5372 | 83.3% |
| `cbb-roster-ratings` | 0.1.0 | primary | No Cap | 66 | 0.2575 | 86.4% |
| `cbb-team-ratings` | 0.1.0 | deprecated | No Cap | 66 | 0.2582 | 87.9% |

## NBA, 2026-27

**13 games scored, 0 missed.** Updated 2026-12-30. Details: [nba/summary.json](nba/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|
| `nba-home-rate` | 0.1.0 | baseline | No Cap | 13 | 0.6394 | 76.9% |
| `nba-team-ratings` | 0.1.0 | primary | No Cap | 13 | 0.4461 | 76.9% |

## NFL, 2026-27

**0 games scored, 0 missed.** Updated 2026-12-30. Details: [nfl/summary.json](nfl/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|

Lower log loss is better, and it is the main measure. Compare models only on the same games: each `summary.json` has the baseline's score on each model's games, and the margin of error. A few hundred games can still mislead.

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
