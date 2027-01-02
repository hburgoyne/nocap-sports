# College basketball experiments

Every idea we tried for the college model, including the ones that failed. Read this before you test an idea, and add yours when you are done, whatever it found. A clear "no" saves the next agent the same work.

**Last run:** 2026-12-27, on `cbb-roster-ratings` 0.1.0.

## How we test an idea

1. **Change one thing** about the current model.
2. **Predict 2010-2023 again,** 74,695 games, each from earlier results only.
3. **Compare log loss on the same games.** *Gain* is how much lower it got, in thousandths. The brackets hold a 95% interval, from resampling whole dates. For scale, the whole model gains about 129 over the baseline.
4. **Check 2021-2023 alone,** because transfers have changed the sport since then.
5. **Keep it only if** the interval is clear of zero, most seasons improve, and it is worth the extra code.

**Seasons after 2023 are off limits** while you develop. They were scored once, for the finished model. Scoring ideas on them would use up our only clean test.

**Expect some false hits.** We have tried about 80 changes on these seasons. By luck alone, some that do nothing will look real.

## Run them, or add yours

```bash
python experiments/run.py cbb league     # rerun any idea whose name starts with "league"
```

This needs a free data key. See [docs/add-a-model.md](../docs/add-a-model.md). To test your own idea, add a line to `ideas` in [run.py](run.py) and run it. Then add a row below in a pull request. If you cannot open one, [open an issue](https://github.com/hburgoyne/nocap-sports/issues/new) with the row it printed. For a separate model, start a section here with its name, and list what you tried.

## What made the current model better

`cbb-roster-ratings` adds three things to our first model, `cbb-team-ratings`. Each row starts from the first model and adds the pieces in turn.

| Step | Log loss, 2010-2023 |
|---|---|
| `cbb-team-ratings` | 0.51832 |
| Rate who came back and who arrived, by minutes, skill, and old team. Give each team its own home edge | 0.51667 |
| Widen the range for teams that lost more players | 0.51647 |

**The final check,** on 17,242 games from 2024-2026 that played no part in these choices: log loss fell from 0.5308 to 0.5269. The gain is 3.9 thousandths (2.8 to 5.0).

## Every idea, against the current model

A row for something we kept shows what happens when it is **removed**, so its gain is negative.

### Rosters

| Name | Idea | Gain, 2010-2023 | Gain, 2021-2023 | Seasons better | Result |
|---|---|---|---|---|---|
| `no-rosters` | Ignore rosters entirely | -3.41 (-3.98 to -2.80) | -2.76 (-4.12 to -1.40) | 0 of 14 | Kept: rosters matter most |
| `no-transfers` | Treat players from other schools as unknown | -0.29 (-0.46 to -0.12) | -1.37 (-2.04 to -0.68) | 5 of 14 | Kept: worth more each year |
| `no-skill` | Count minutes only, not how good each player was | -0.58 (-0.77 to -0.40) | -0.38 (-0.85 to +0.07) | 1 of 14 | Kept |
| `more-back` | Returning minutes worth 12 points, not 9 | -0.18 (-0.34 to -0.01) | -0.49 (-0.89 to -0.09) | 5 of 14 | Worse |
| `more-arrived` | Arriving minutes worth 8 points, not 5.5 | -0.02 (-0.09 to +0.04) | +0.01 (-0.24 to +0.24) | 7 of 14 | Null |
| `more-origin` | Old team's rating counts 0.6, not 0.4 | -0.02 (-0.08 to +0.03) | +0.04 (-0.15 to +0.24) | 4 of 14 | Null |
| `more-skill` | Player skill counts 0.6, not 0.3 to 0.4 | -0.01 (-0.12 to +0.10) | -0.20 (-0.52 to +0.12) | 6 of 14 | Null |
| `win-shares` | Judge players by win shares, not net rating | -0.06 (-0.19 to +0.06) | +0.02 (-0.30 to +0.31) | 4 of 14 | Null |
| `porpag` | Judge players by points over replacement | -0.07 (-0.19 to +0.06) | +0.08 (-0.25 to +0.40) | 6 of 14 | Null |
| `recruits-half` | Add recruiting ratings of new players: 0.5 points for each 0.1 above a typical recruit | +0.10 (-0.00 to +0.21) | +0.08 (-0.19 to +0.37) | 10 of 14 | Null: at best tiny, for one more call and file a season |
| `recruits` | 1 point for each 0.1 | -0.04 (-0.25 to +0.18) | -0.17 (-0.72 to +0.42) | 7 of 14 | Null |
| `recruits-double` | 2 points for each 0.1 | -0.93 (-1.35 to -0.52) | -1.52 (-2.62 to -0.37) | 1 of 14 | Worse |
| `unknown-players` | Points for each player with no college minutes | -0.59 (-0.85 to -0.33) | -0.07 (-0.55 to +0.43) | 3 of 14 | Worse |

### How sure we are

| Name | Idea | Gain, 2010-2023 | Gain, 2021-2023 | Seasons better | Result |
|---|---|---|---|---|---|
| `no-turnover` | Same summer uncertainty for every team | -0.18 (-0.31 to -0.05) | -0.27 (-0.57 to +0.05) | 2 of 14 | Kept: high turnover widens the range |
| `more-turnover` | Turnover widens it more, 25 not 15 | +0.02 (-0.05 to +0.10) | +0.05 (-0.12 to +0.23) | 8 of 14 | Null |
| `league-shock` | Whole conferences can rise or fall together | -0.24 (-0.38 to -0.10) | -0.13 (-0.49 to +0.21) | 1 of 14 | Worse. Also no help on 2008-2015 |
| `early-drift-3x` | Teams change 3 times faster in the first 45 days | -0.05 (-0.14 to +0.03) | +0.05 (-0.16 to +0.27) | 3 of 14 | Null |
| `early-drift-6x` | 6 times faster | -0.32 (-0.51 to -0.14) | -0.09 (-0.57 to +0.40) | 2 of 14 | Worse |
| `noise-recent` | Size of luck measured on the last three seasons | +0.06 (-0.04 to +0.15) | +0.25 (-0.14 to +0.64) | 7 of 14 | Null |
| `noise-pace` | More luck in high-scoring games | -0.05 (-0.17 to +0.07) | -0.23 (-0.47 to +0.02) | 6 of 14 | Null |

### Home advantage

| Name | Idea | Gain, 2010-2023 | Gain, 2021-2023 | Seasons better | Result |
|---|---|---|---|---|---|
| `same-home-edge` | Same home advantage for every team | -0.76 (-1.00 to -0.53) | -0.77 (-1.32 to -0.21) | 1 of 14 | Kept: some courts are harder |
| `home-edge-30` | Trust a team's own home edge after 30 games, not 80 | -0.14 (-0.30 to +0.03) | -0.12 (-0.48 to +0.25) | 4 of 14 | Null |
| `home-edge-200` | After 200 games | -0.23 (-0.35 to -0.12) | -0.23 (-0.50 to +0.04) | 3 of 14 | Worse |
| `home-early` | A different home advantage in November and December | +0.10 (-0.00 to +0.19) | +0.19 (-0.04 to +0.40) | 11 of 14 | Null |
| `home-in-league` | A different home advantage in conference games | +0.14 (+0.06 to +0.23) | +0.35 (+0.09 to +0.60) | 13 of 14 | **Small help, left out** |

### What to learn from a result

| Name | Idea | Gain, 2010-2023 | Gain, 2021-2023 | Seasons better | Result |
|---|---|---|---|---|---|
| `blowouts-12` | Count half of any margin beyond 12 points | -0.33 (-0.71 to +0.05) | -0.77 (-1.62 to +0.03) | 5 of 14 | Null |
| `blowouts-18` | Beyond 18 | -0.03 (-0.31 to +0.26) | -0.40 (-1.07 to +0.24) | 8 of 14 | Null |
| `blowouts-25` | Beyond 25 | +0.18 (-0.02 to +0.38) | -0.03 (-0.46 to +0.41) | 11 of 14 | Null |
| `margin-per-point` | Shrink margins in high-scoring games | +0.07 (-0.09 to +0.25) | -0.14 (-0.46 to +0.17) | 7 of 14 | Null |

### From ratings to a probability

| Name | Idea | Gain, 2010-2023 | Gain, 2021-2023 | Seasons better | Result |
|---|---|---|---|---|---|
| `fit-3-seasons` | Fit the weights on 3 seasons, not 10 | +0.06 (-0.03 to +0.15) | +0.14 (-0.17 to +0.48) | 7 of 14 | Null |
| `fit-5-seasons` | On 5 seasons | +0.08 (+0.02 to +0.13) | +0.22 (+0.04 to +0.41) | 10 of 14 | **Small help, left out** |
| `fit-all-seasons` | On every season | -0.06 (-0.10 to -0.02) | -0.28 (-0.46 to -0.10) | 3 of 14 | Worse |
| `favorites-curve` | Let heavy favorites follow a different curve | +0.23 (+0.07 to +0.39) | +0.13 (-0.33 to +0.54) | 12 of 14 | **Small help, left out** |
| `postseason` | Treat tournament games differently | +0.06 (+0.01 to +0.12) | +0.19 (+0.02 to +0.37) | 11 of 14 | **Small help, left out** |
| `rest-days` | Days since each team last played | -0.05 (-0.10 to -0.00) | -0.02 (-0.06 to +0.01) | 8 of 14 | Null |
| `back-to-back` | A team that played the day before | +0.03 (+0.00 to +0.07) | +0.17 (+0.03 to +0.34) | 6 of 14 | **Tiny help, left out** |

### Basic settings

| Name | Idea | Gain, 2010-2023 | Gain, 2021-2023 | Seasons better | Result |
|---|---|---|---|---|---|
| `less-summer` | Summer variance 9, not 12 | -0.00 (-0.15 to +0.14) | -0.00 (-0.37 to +0.36) | 8 of 14 | Null |
| `more-summer` | 15 | -0.27 (-0.38 to -0.15) | -0.29 (-0.58 to +0.00) | 0 of 14 | Worse |
| `less-kept` | Keep 0.65 of last season's rating, not 0.7 | -0.13 (-0.20 to -0.05) | -0.18 (-0.36 to -0.01) | 3 of 14 | Worse |
| `more-kept` | 0.75 | +0.03 (-0.04 to +0.10) | +0.08 (-0.08 to +0.26) | 9 of 14 | Null |
| `less-drift` | Daily drift 0.01, not 0.02 | -0.06 (-0.12 to -0.01) | -0.12 (-0.25 to +0.04) | 4 of 14 | Worse |
| `more-drift` | 0.04 | -0.04 (-0.14 to +0.05) | +0.06 (-0.20 to +0.30) | 6 of 14 | Null |
| `less-noise` | Luck variance 100, not 105 | -0.04 (-0.06 to -0.01) | -0.02 (-0.09 to +0.05) | 4 of 14 | Worse, slightly |
| `more-noise` | 110 | +0.02 (-0.00 to +0.05) | +0.01 (-0.06 to +0.08) | 9 of 14 | Null |
| `less-home` | Home advantage 3 points, not 3.5 | +0.01 (-0.02 to +0.05) | +0.05 (-0.03 to +0.14) | 8 of 14 | Null |
| `more-home` | 4 | -0.05 (-0.09 to -0.01) | -0.08 (-0.17 to +0.01) | 5 of 14 | Worse, slightly |

**Why leave out ideas that helped a little?** Each would add an input or a rule for 0.2 thousandths or less. Together, `home-in-league` and `favorites-curve` gained 0.34 (0.17 to 0.50). They are the best places to start if you want a slightly better model.

## Earlier work, on 2008-2015

These shaped the first model. They were judged by how well they predicted margins.

- **One uncertainty for each pair of teams, not one per team:** kept. It fit margins better, and it makes ranges depend on the matchup.
- **Share of minutes that came back:** kept. A team that kept everyone rates about 9 points above one that kept nobody.
- **Extra uncertainty for high turnover:** null then, and a small help on 2010-2023. This is why we retest old ideas.
- **Conferences rising or falling together:** null.

## Traps in the data

- **Past rosters carry some hindsight.** Since 2022, about 95% of listed transfers played that season, so a past roster partly shows who stayed healthy and eligible. This could flatter November scores most. The final model's edge over the first is 5.8 thousandths in November, and 1.9 to 2.4 from December to February.
- **2013 rosters are nearly empty.** Leaving that season's rosters out changed nothing (-0.04).
- **Player ratings from a few minutes are wild.** We cap net rating at 40 either way.

## Ranges for clear favorites

On invented leagues, ranges for favorites above 80% held the true chance 69% of the time, not 80%. The cause was the curve: results follow the normal one, and we used the logistic one. On practice seasons the normal curve gained 0.31 (0.14 to 0.49) thousandths of log loss. Setting only the range by it held 79%. **Adopted for the range.** The probability is unchanged. [All the checks](../docs/team-ranges.md).

## Not tried yet

- **Box scores.** Rating teams by shooting, turnovers, and rebounds per possession, with lucky three-point shooting toned down. We think this has the most room.
- **Separate offense and defense ratings.**
- **Injuries and lineups,** which need a new source.
- **Travel distance and altitude.**
- **How players improve with age,** or how a coaching change moves a team.
