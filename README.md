# 🧢 No Cap: live record

Predictions saved before each game, and scored after it.

## ATP tennis, 2027

**0 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2027-01-02. Details: [atp/summary.json](atp/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|

## Men's college basketball, 2026-27

**162 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2027-01-02. Details: [cbb/summary.json](cbb/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|
| `cbb-home-rate` | 0.1.0 | baseline | No Cap | 162 | 0.6375 | 66.7% |
| `cbb-roster-ratings` | 0.1.0 | primary | No Cap | 162 | 0.4402 | 77.8% |
| `cbb-team-ratings` | 0.1.0 | deprecated | No Cap | 162 | 0.4444 | 77.8% |

## College football, 2026-27

**0 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2027-01-02. Details: [cfb/summary.json](cfb/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|

## NBA, 2026-27

**32 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2027-01-02. Details: [nba/summary.json](nba/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|
| `nba-home-rate` | 0.1.0 | baseline | No Cap | 32 | 0.6715 | 62.5% |
| `nba-home-rate` | 0.2.0 | baseline | No Cap | 5 | 0.6771 | 60.0% |
| `nba-team-ratings` | 0.1.0 | primary | No Cap | 32 | 0.4343 | 78.1% |
| `nba-team-ratings` | 0.2.0 | primary | No Cap | 5 | 0.3969 | 80.0% |

## NFL, 2026-27

**1 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2027-01-02. Details: [nfl/summary.json](nfl/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|
| `nfl-home-rate` | 0.1.0 | baseline | No Cap | 1 | 0.6061 | 100.0% |
| `nfl-injury-ratings` | 0.1.0 | primary | No Cap | 1 | 0.2482 | 100.0% |
| `nfl-team-ratings` | 0.1.0 | baseline | No Cap | 1 | 0.3666 | 100.0% |

## NHL, 2026-27

**4 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2027-01-02. Details: [nhl/summary.json](nhl/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|
| `nhl-home-rate` | 0.1.0 | baseline | No Cap | 4 | 0.6956 | 50.0% |
| `nhl-team-ratings` | 0.1.0 | primary | No Cap | 4 | 0.7203 | 50.0% |

## WTA tennis, 2027

**0 games scored, 0 missed.** **Too few to judge a model by.** We will call it evidence at 1,000. Updated 2027-01-02. Details: [wta/summary.json](wta/summary.json).

| Model | Version | Status | Author | Games | Log loss | Accuracy |
|---|---|---|---|---|---|---|

Lower log loss is better, and it is the main measure. Compare models only on the same games: each `summary.json` has the baseline's score on each model's games, and the margin of error once there are 10 days of games. A few hundred games can still mislead.

## Rules

- Saved predictions are never edited. Each `.csv` file is one run, and this branch's history shows when it was added.
- For each game, the last prediction saved at least 15 minutes before the start counts. For tennis it is an hour, because start times move.
- A game waits, neither scored nor missed, until the source gives its real start time.
- A game with no prediction in time counts as missed. It is never filled in later.
- A prediction counts only for the two teams it names. If the source changes the matchup, the game counts as missed unless we predicted the new one in time.
- A changed model gets a new version number and its own row.
- [How models become primary, and when they retire](https://github.com/hburgoyne/nocap-sports/blob/main/docs/model-status.md).
- With many models, one will look best by luck. Check the margin of error before you believe a ranking.
- Anyone can [add a college model](https://github.com/hburgoyne/nocap-sports/blob/main/docs/add-a-model.md).
- College basketball games count only between two Division I teams, and college football games only between two FBS teams.
- NBA version 0.2.0 counts who is out, by our injury list that day. Version 0.1.0 does not, and runs beside it to show what that is worth.
- Tennis counts only completed singles matches with a known start. Retirements and walkovers are left out.
- Tennis starts are the listed ones, because our source does not say when play began. Once a listed start has passed, we assume that play began, so a prediction saved after a suspension or a delay never counts.
- Baseball predictions are saved without the starting pitchers, because we have no source that names them in time.

Code: [nocap-sports](https://github.com/hburgoyne/nocap-sports). Tennis data from AcesAPI. Data provided by CollegeBasketballData.com. Data provided by CollegeFootballData.com. NBA results from BALLDONTLIE. NFL data from nflverse, CC BY 4.0. NHL results from BALLDONTLIE and Puck API.
