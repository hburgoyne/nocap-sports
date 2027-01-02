# NHL experiments

Every idea we tried for the NHL model, including the ones that failed. Read this before you test an idea, and add yours when you are done, whatever it found.

**Last run:** 2027-01-01, on `nhl-team-ratings` 0.1.0.

## How we test an idea

The method is the same as for [college basketball](cbb.md#how-we-test-an-idea), with these seasons:

- **Practice:** 2014-2022, 11,558 games. The code never loads later ones while you develop.
- **Final check:** 2023-2026, 5,592 games. They are now used up, and so is 2026-27 through December. The live record is the next clean test.

We first built the model on SportsDataverse's free NHL files, privately, because we did not yet have data that we may use commercially. A search over about 60 values, one setting at a time, chose the settings there. Everything below, and the published model, was then run again on BALLDONTLIE's data, and the scores matched to four decimals.

```bash
python experiments/run.py nhl shots     # rerun any idea whose name starts with "shots"
```

This needs a BALLDONTLIE key with a paid NHL plan. Without one, maintainers can run the "League test" workflow on our private archive.

## The final check

On 2023-2026, log loss was 0.6671, against 0.6909 for the home win rate.

## Every idea, against the current model

*Gain* is how much lower log loss got, in thousandths, with a 95% interval. For scale, the whole model gains about 24 over the baseline on the final check. A row for something we kept shows what happens when it is **removed**, so its gain is negative. "Null" means the interval includes zero.

### What to learn from a result

| Name | Idea | Gain, 2014-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `shots-none` | Goals only | -1.59 (-2.44 to -0.72) | -2.02 (-3.46 to -0.54) | 1 of 9 | **Kept the blend:** shots clearly help |
| `shots-fifth` | 20% shots, not 40% | -0.63 (-1.12 to -0.14) | -0.84 (-1.67 to +0.01) | 2 of 9 | Worse |
| `shots-more` | 60% shots | -0.27 (-0.90 to +0.35) | -0.22 (-1.36 to +0.90) | 3 of 9 | Null |
| `shots-most` | 80% | -2.33 (-3.66 to -0.99) | -2.87 (-5.46 to -0.25) | 1 of 9 | Worse |
| `shots-only` | Shots only | -6.71 (-8.78 to -4.64) | -9.39 (-13.76 to -5.14) | 0 of 9 | Much worse: goals matter too |
| `overtime-half` | A win in overtime or a shootout counts as half a goal | +0.00 (-0.13 to +0.14) | +0.00 (-0.25 to +0.25) | 5 of 9 | Null |
| `overtime-tie` | It counts as a tie | -0.06 (-0.33 to +0.21) | -0.08 (-0.58 to +0.42) | 3 of 9 | Null |
| `noise-pace` | More luck in high-scoring games | +0.16 (-0.07 to +0.38) | +0.23 (-0.24 to +0.70) | 6 of 9 | Null |

### Tired legs and time of year

| Name | Idea | Gain, 2014-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `no-tired` | Ignore who played the night before | -1.31 (-2.29 to -0.34) | -2.09 (-3.93 to -0.37) | 3 of 9 | Kept: costs a team about 0.3 goals |
| `less-tired` | Worth 0.15 goals | -0.20 (-0.69 to +0.28) | -0.58 (-1.51 to +0.29) | 3 of 9 | Null |
| `more-tired` | Worth 0.45 goals | -0.57 (-1.01 to -0.13) | -0.32 (-1.16 to +0.56) | 1 of 9 | Worse |
| `rest-advantage` | Also count longer rest, up to 4 days | +0.01 (-0.19 to +0.21) | -0.05 (-0.43 to +0.32) | 5 of 9 | Null |
| `rest-days` | Days since each team last played, up to a week | +0.04 (-0.32 to +0.40) | -0.11 (-0.87 to +0.63) | 5 of 9 | Null |
| `third-game-in-four-nights` | Also count a third game in four nights | -0.07 (-0.23 to +0.08) | -0.05 (-0.41 to +0.33) | 4 of 9 | Null |
| `playoff-home` | A different home advantage in the postseason | -0.21 (-0.50 to +0.05) | -0.31 (-0.76 to +0.14) | 3 of 9 | Null |
| `postseason` | Treat postseason games differently | -0.02 (-0.23 to +0.18) | +0.15 (-0.36 to +0.65) | 6 of 9 | Null |
| `late-season` | Trust ratings less in March and April | -0.04 (-0.26 to +0.19) | -0.12 (-0.86 to +0.59) | 4 of 9 | Null |
| `home-early` | A different home advantage in November and December | +0.12 (-0.24 to +0.47) | -0.09 (-0.69 to +0.49) | 6 of 9 | Null |
| `early-drift-3x` | Teams change 3 times faster in the first 45 days | -0.07 (-0.26 to +0.12) | +0.06 (-0.31 to +0.41) | 3 of 9 | Null |
| `early-drift-6x` | 6 times faster | -0.28 (-0.67 to +0.10) | -0.04 (-0.79 to +0.67) | 3 of 9 | Null |

### Home advantage

| Name | Idea | Gain, 2014-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `home-edge-30` | Each team has its own, trusted after 30 games | -0.83 (-1.38 to -0.27) | -0.50 (-1.73 to +0.70) | 3 of 9 | Worse. We use the same one for everyone |
| `home-edge-200` | After 200 games | -0.13 (-0.31 to +0.06) | +0.02 (-0.38 to +0.41) | 3 of 9 | Null |

### From ratings to a probability

| Name | Idea | Gain, 2014-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `fit-3-seasons` | Fit the weights on 3 seasons, not 4 | -0.16 (-0.38 to +0.05) | -0.27 (-0.62 to +0.08) | 2 of 9 | Null |
| `fit-5-seasons` | On 5 | +0.05 (-0.09 to +0.20) | -0.07 (-0.27 to +0.13) | 4 of 9 | Null |
| `fit-6-seasons` | On 6 | -0.03 (-0.17 to +0.13) | -0.07 (-0.24 to +0.11) | 4 of 9 | Null |
| `fit-10-seasons` | On 10 | -0.11 (-0.29 to +0.09) | -0.29 (-0.68 to +0.08) | 2 of 9 | Null |
| `fit-all-seasons` | On every season | -0.18 (-0.39 to +0.04) | -0.53 (-1.04 to -0.04) | 2 of 9 | Null, and worse lately |
| `favorites-curve` | Let heavy favorites follow a different curve | -0.14 (-0.41 to +0.14) | -0.08 (-0.25 to +0.07) | 1 of 9 | Null |

### Basic settings

| Name | Idea | Gain, 2014-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `goals-less-noise` | Luck variance 2.5, not 3 | -0.05 (-0.16 to +0.06) | -0.11 (-0.32 to +0.09) | 3 of 9 | Null |
| `goals-more-noise` | 3.5 | +0.01 (-0.08 to +0.10) | +0.05 (-0.12 to +0.23) | 5 of 9 | Null |
| `goals-less-home` | Home advantage 0.05 goals, not 0.15 | +0.04 (-0.01 to +0.08) | +0.06 (-0.04 to +0.15) | 7 of 9 | Null |
| `goals-more-home` | 0.25 | -0.04 (-0.09 to +0.00) | -0.07 (-0.16 to +0.03) | 2 of 9 | Null |
| `less-summer` | Less change over the summer | -0.00 (-0.04 to +0.04) | +0.00 (-0.07 to +0.08) | 5 of 9 | Null |
| `more-summer` | More | -0.00 (-0.04 to +0.03) | -0.01 (-0.08 to +0.06) | 4 of 9 | Null |
| `less-kept` | Keep 0.85 of last season's rating, not 0.9 | -0.00 (-0.07 to +0.06) | -0.02 (-0.15 to +0.11) | 5 of 9 | Null |
| `more-kept` | 0.95 | -0.01 (-0.07 to +0.05) | -0.00 (-0.12 to +0.11) | 4 of 9 | Null |
| `less-drift` | Half the daily drift | -0.08 (-0.39 to +0.24) | +0.10 (-0.50 to +0.71) | 4 of 9 | Null |
| `more-drift` | Twice the daily drift | -0.32 (-0.66 to +0.03) | -0.63 (-1.29 to +0.04) | 2 of 9 | Null |

## Goalies

Each starter's record of goals saved above average, from earlier games only, was added as news about the player. It used the goalie who really started, so it is a best case. This ran on SportsDataverse's box scores, because BALLDONTLIE's do not mark starters. Here *gain* is in thousandths over the model without goalies, with settings chosen separately for each on the practice seasons.

| Seasons | Gain |
|---|---|
| Practice, 2014-2022 | +0.45 (-0.19 to +1.10) |
| Final check, 2023-2026 | -0.15 (-1.16 to +0.87) |

**Null, so left out.** Save records are mostly luck over a season or two, and a team's rating already reflects its usual goalie.

Leaving out goals scored into an empty net helped a little, by 0.2 thousandths in practice and 0.4 (-0.1 to +0.9) in the final check. BALLDONTLIE's list of games does not mark them, so we count them.

## Narrower ranges

Our first settings gave ranges that held about 89% of win totals, not 80%. The cause: ratings learn from a blend of goals and shots, which has less luck in it than goals alone, but the settings assumed as much luck as in goals. Scaling four variances together (luck, daily drift, summer change, and new teams) narrows every range and changes no probability.

Share of win totals inside the 80% range, averaged over ranges set 0, 35, 70, and 105 days into each season:

| Scale | Practice, 2014-2022 | 2023-2026 |
|---|---|---|
| 1 (first settings) | 88% | 89% |
| 0.8 | 85% | 86% |
| 0.65 | 82% | 83% |
| **0.5 (kept)** | **80%** | **80%** |
| 0.4 | 78% | 78% |
| 0.3 | 75% | 74% |

We chose by the practice column. The check behind this table slightly overstated coverage until 2027-01-02. Corrected, the kept scale holds 78% on opening day and 79% ten weeks in.

**Narrower still? Not for now.** Measured directly with `scripts/ranges.py` ([how](../docs/uncertainty.md#how-we-check-the-ranges)), the real error was 0.56 of the claimed variance on practice seasons (0.44 to 0.69), but 0.95 on 2023-2026 (0.68 to 1.18). A range set on practice seasons would have been too narrow since, so we kept this one.

## Worth trying next

- **Shot quality,** such as expected goals, in place of plain shots. It needs play-by-play.
- **Who is out.** It helped most in the NBA. Our archive has each player's box scores.
- **Single-game ranges.** Find out why our error about teams grew after 2022, before changing the width.
