# 🧢 No Cap: live record

Predictions for men's college basketball, season ending 2027, saved before each game and scored after it.

**0 games scored, 0 missed.** Updated 2026-12-27.

| Model | Version | Games | Log loss | Accuracy |
|---|---|---|---|---|

Lower log loss is better, and it is the main measure. Compare models only on the same games: [summary.json](summary.json) has the baseline's score on each model's games, and the margin of error. A few hundred games can still mislead.

## Rules

- Saved predictions are never edited. Each file in `cbb/` is one run, and this branch's history shows when it was added.
- For each game, the last prediction saved at least 15 minutes before the start counts.
- A game with no prediction in time counts as missed. It is never filled in later.
- A changed model gets a new version number and its own row.
- Only games between two Division I teams count.

Code: [nocap-sports](https://github.com/hburgoyne/nocap-sports). Data provided by CollegeBasketballData.com.
