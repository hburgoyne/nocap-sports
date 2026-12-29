# NFL experiments

Every idea we tried for the NFL model, including the ones that failed. Read this before you test an idea, and add yours when you are done, whatever it found.

**Last run:** 2026-12-28, on `nfl-injury-ratings` 0.1.0.

## How we test an idea

The method is the same as for [college basketball](cbb.md#how-we-test-an-idea), with these seasons, each named for the year it starts:

- **Practice:** 2010-2021, 3,214 games. The code never loads later ones while you develop.
- **Final check:** 2022-2026, 1,373 games. We scored them once, for the finished models, so they are now used up. The live record is the next clean test.

An NFL season has only about 280 games. Even 12 seasons cannot confirm a gain much smaller than 1 thousandth, so "null" here often means "too small to see".

```bash
python experiments/run.py nfl quarterback     # rerun any idea whose name starts with "quarterback"
```

No data key is needed. The first run downloads about 450 MB from nflverse.

## The final check

| Model | Log loss, 2022-2026 |
|---|---|
| Home win rate | 0.6886 |
| Scores only: `nfl-team-ratings` | 0.6323 |
| Plus last week's quarterback, with no injury news | 0.6321 |
| Plus the quarterback who started | 0.6252 |
| Plus other missing regulars: `nfl-injury-ratings` | **0.6202** |

- **Knowing who is out today is what helps.** Knowing how good last week's quarterback was added almost nothing beyond the scores.
- **Missing regulars passed here, after a null result in practice.** They gained 5.0 thousandths (2.2 to 8.2) over the quarterback alone. We had set their worth, half a point each, before the check, and took the versions with and without them into it. One gain on seasons this few could still be partly luck, so watch the live record.
- **One fix came after the check.** Before 2016, over half of the players listed on reserve in fact played that week. We now ignore reserve lists from those years. The score stayed at 0.6202.

## Every idea, against the current model

*Gain* is how much lower log loss got, in thousandths, with a 95% interval. For scale, the whole model gains about 68 over the baseline. A row for something we kept shows what happens when it is **removed**, so its gain is negative.

### Quarterbacks

A quarterback's value is the points he adds per play over his career, against the league, times 30. A new one counts as 250 plays slightly below average.

| Name | Idea | Gain, 2010-2021 | Gain, 2019-2021 | Seasons better | Result |
|---|---|---|---|---|---|
| `no-news` | Ignore quarterbacks and injuries | -9.81 (-14.74 to -4.96) | -14.51 (-25.24 to -4.10) | 0 of 12 | **Kept: the largest gain of anything we tried** |
| `last-weeks-quarterback` | Assume last week's starter plays, and ignore injuries | -6.01 (-10.30 to -1.65) | -3.93 (-14.27 to +5.70) | 1 of 12 | Kept the named starter |
| `last-weeks-quarterback-unless-out` | The same, unless the injury report rules him out | -4.64 (-8.75 to -0.50) | -2.32 (-12.51 to +7.52) | 2 of 12 | Kept the named starter |
| `quarterback-worth-less` | Worth 22 points for each point per play, not 30 | -0.80 (-1.89 to +0.26) | -2.87 (-5.07 to -0.49) | 4 of 12 | Null, and worse lately |
| `quarterback-worth-more` | Worth 38 | +0.05 (-0.87 to +0.99) | +1.98 (-0.10 to +4.01) | 4 of 12 | Null |
| `quarterback-trust-sooner` | A new quarterback counts as 125 plays of unknown, not 250 | -0.03 (-0.76 to +0.66) | +0.50 (-1.14 to +2.07) | 6 of 12 | Null |
| `quarterback-trust-later` | As 500 plays | -0.44 (-1.13 to +0.25) | -1.15 (-2.53 to +0.24) | 4 of 12 | Null |
| `new-quarterback-average` | A new quarterback is average, not slightly below | -1.67 (-2.95 to -0.34) | -2.29 (-5.22 to +0.65) | 2 of 12 | Worse |
| `new-quarterback-worse` | A new quarterback is well below average | +0.36 (-0.72 to +1.43) | +0.93 (-1.54 to +3.36) | 7 of 12 | Null |

### Other missing players

A regular who is out or on reserve costs his team half a point, less if he plays part of the time.

| Name | Idea | Gain, 2010-2021 | Gain, 2019-2021 | Seasons better | Result |
|---|---|---|---|---|---|
| `quarterback-only` | Ignore everyone but the quarterback | -0.33 (-2.12 to +1.47) | +2.13 (-3.23 to +7.59) | 3 of 12 | Null here, but clear in the final check above. **Kept** |
| `missing-worth-half` | A quarter of a point each | +0.12 (-0.76 to +1.02) | +1.58 (-1.04 to +4.24) | 3 of 12 | Null |
| `missing-worth-double` | A full point each | -1.77 (-3.46 to -0.11) | -5.60 (-10.50 to -0.75) | 3 of 12 | Worse |
| `missing-report-only` | Count the weekly report, but not the reserve list | +0.21 (-1.05 to +1.58) | +2.09 (-2.04 to +6.27) | 2 of 12 | Null |
| `missing-recent-role` | Judge a player's role mostly by his last few games | -0.01 (-0.30 to +0.28) | +0.64 (-0.17 to +1.44) | 5 of 12 | Null |

### The game

| Name | Idea | Gain, 2010-2021 | Gain, 2019-2021 | Seasons better | Result |
|---|---|---|---|---|---|
| `division` | A different home advantage in division games | -0.13 (-1.44 to +1.18) | -0.63 (-3.12 to +1.80) | 5 of 12 | Null |
| `dome` | Indoors | -0.16 (-0.69 to +0.34) | -0.48 (-1.57 to +0.61) | 5 of 12 | Null |
| `cold` | Below 35 degrees | -0.58 (-1.45 to +0.23) | +0.02 (-0.06 to +0.13) | 4 of 12 | Null |
| `wind` | At 15 mph or more | -0.28 (-0.76 to +0.19) | -0.67 (-1.17 to -0.18) | 4 of 12 | Null, and worse lately |
| `bye` | Coming off a bye | +0.27 (-0.90 to +1.40) | -1.03 (-2.94 to +0.65) | 7 of 12 | Null |
| `rest-days` | Days since each team last played, up to a week | -0.12 (-0.98 to +0.72) | -0.73 (-2.56 to +1.06) | 7 of 12 | Null |
| `playoff-home` | A different home advantage in the playoffs | -0.17 (-0.58 to +0.16) | -0.12 (-0.70 to +0.35) | 5 of 12 | Null |
| `postseason` | Treat playoff games differently | -0.33 (-0.76 to +0.10) | +0.11 (-0.52 to +0.84) | 5 of 12 | Null |
| `late-season` | Trust ratings less from week 16 on, when some teams rest players | -0.30 (-1.41 to +0.83) | +0.15 (-0.72 to +0.99) | 5 of 12 | Null |
| `home-early` | A different home advantage from November on | -0.12 (-1.41 to +1.12) | -1.78 (-3.55 to -0.01) | 7 of 12 | Null |

### Home advantage

| Name | Idea | Gain, 2010-2021 | Gain, 2019-2021 | Seasons better | Result |
|---|---|---|---|---|---|
| `home-edge-30` | Give each team its own edge, trusted after 30 games | +0.56 (-1.28 to +2.53) | +1.52 (-2.30 to +5.12) | 8 of 12 | Null |
| `home-edge-200` | After 200 games | +0.41 (-0.07 to +0.96) | +0.65 (-0.39 to +1.62) | 10 of 12 | Null, though 10 of 12 seasons improved |

### What to learn from a result

| Name | Idea | Gain, 2010-2021 | Gain, 2019-2021 | Seasons better | Result |
|---|---|---|---|---|---|
| `blowouts-12` | Count half of any margin beyond 12 points | +0.50 (-0.72 to +1.74) | +2.75 (-0.23 to +5.81) | 7 of 12 | Null |
| `blowouts-14` | Beyond 14 | +0.64 (-0.49 to +1.74) | +2.58 (-0.07 to +5.26) | 6 of 12 | Null |
| `blowouts-18` | Beyond 18 | +0.64 (-0.22 to +1.49) | +2.13 (+0.10 to +4.19) | 7 of 12 | Null |
| `blowouts-21` | Beyond 21 | +0.57 (-0.15 to +1.26) | +1.81 (+0.20 to +3.50) | 8 of 12 | Null, but clear in the last three seasons |
| `blowouts-25` | Beyond 25 | +0.34 (-0.16 to +0.84) | +1.08 (-0.01 to +2.25) | 7 of 12 | Null |
| `blowouts-21-fit-5` | `blowouts-21` and `fit-5-seasons` together | +0.90 (-0.08 to +1.88) | +3.01 (+1.07 to +5.05) | 7 of 12 | Null, but the best lead we have |
| `recent-noise-and-blowouts` | `noise-recent` and `blowouts-25` together | -0.53 (-1.60 to +0.44) | -1.23 (-3.72 to +1.24) | 5 of 12 | Null |
| `margin-per-point` | Shrink margins in high-scoring games | -0.99 (-1.99 to -0.04) | -2.28 (-4.35 to -0.26) | 2 of 12 | Worse |

### How sure we are

| Name | Idea | Gain, 2010-2021 | Gain, 2019-2021 | Seasons better | Result |
|---|---|---|---|---|---|
| `early-drift-3x` | Teams change 3 times faster in the first 45 days | -0.32 (-1.02 to +0.40) | -1.52 (-2.89 to -0.07) | 7 of 12 | Null, and worse lately |
| `early-drift-6x` | 6 times faster | -1.13 (-2.62 to +0.39) | -3.52 (-6.34 to -0.52) | 5 of 12 | Null, and worse lately |
| `noise-recent` | Size of luck measured on the last three seasons | -0.88 (-1.79 to +0.01) | -2.38 (-4.81 to +0.03) | 6 of 12 | Null |
| `noise-pace` | More luck in high-scoring games | +0.12 (-0.63 to +0.82) | -0.56 (-2.08 to +0.91) | 8 of 12 | Null |

### From ratings to a probability

| Name | Idea | Gain, 2010-2021 | Gain, 2019-2021 | Seasons better | Result |
|---|---|---|---|---|---|
| `fit-3-seasons` | Fit the weights on 3 seasons, not 10 | +0.30 (-0.72 to +1.40) | +1.74 (-1.07 to +4.50) | 7 of 12 | Null |
| `fit-5-seasons` | On 5 seasons | +0.33 (-0.32 to +0.98) | +1.15 (-0.18 to +2.57) | 8 of 12 | Null |
| `fit-all-seasons` | On every season | -0.50 (-1.41 to +0.41) | +0.25 (-2.18 to +2.64) | 2 of 12 | Null |
| `favorites-curve` | Let heavy favorites follow a different curve | -0.10 (-0.30 to +0.09) | -0.21 (-0.52 to +0.04) | 5 of 12 | Null |

### Basic settings

Moving any of them did not clearly help: `less-summer`, `more-summer`, `less-kept`, `more-kept`, `less-drift`, `more-drift`, `less-noise`, `more-noise`, `less-home`, `more-home`. Gains ran from -0.45 to +0.15.

### Tried in an earlier script

These are not in `run.py`. They were measured on 2014-2021, against the model with quarterbacks only.

- **A different worth for each position group,** such as linemen or receivers: no better than one number for all.
- **Counting only new absences,** on the theory that ratings already reflect old ones: null or worse.

### Averaging with betting odds

Our model added nothing to closing odds on 2022-2026. See [the comparison](../docs/evaluation.md#compared-with-betting-odds).

## Best untried ideas

1. **Soften blowouts and fit on five seasons.** Clear in 2019-2021, and just short of clear over 12 seasons.
2. **How good the missing players are,** not only how much they play.
3. **Doubt about the quarterback in the range.** A rookie's value is a guess, and the range does not say so yet.
4. **Points per play instead of final scores** for team ratings. Turnovers and garbage time make scores noisy.
