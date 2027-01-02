# College football experiments

Every idea we tried for the college football model, including the ones that failed. Read this before you test an idea, and add yours when you are done, whatever it found.

**Last run:** 2027-01-01, on `cfb-team-ratings` 0.1.0.

## How we test an idea

The method is the same as for [college basketball](cbb.md#how-we-test-an-idea), with these seasons, each named for the year it starts:

- **Practice:** 2010-2022, 9,589 games between two teams in the top division (FBS). The code never loads later ones while you develop.
- **Final check:** 2023-2025, 2,398 games, scored once for the finished model. They are now used up. The live record is the next clean test.
- **2026 through January 1:** 813 games, scored after the fact. Nothing was chosen by them, but they were not predicted in advance, so they are not part of the live record.

Results start in 2001, so that ratings have settled by 2010.

```bash
python experiments/run.py cfb blowouts     # rerun any idea whose name starts with "blowouts"
```

This needs a free [CollegeFootballData.com](https://collegefootballdata.com/key) key, saved as `CBBD_API_KEY`. The same key and monthly limit cover college basketball. The first run uses about 52 of the 1,000 free calls a month.

## The final check

| Games | Home win rate | `cfb-team-ratings` | Winners picked |
|---|---|---|---|
| 2023-2025 (2,398) | 0.6777 | **0.5364** | 71.9% |
| of those, bowls and playoffs (134) | 0.6895 | 0.6805 | 62.7% |
| 2026 through January 1, after the fact (813) | 0.6751 | 0.5402 | 72.4% |
| of those, bowls and playoffs (38) | 0.6905 | 0.5279 | 78.9% |

**Bowls and playoffs are the weak spot.** On the 2023-2025 ones, the gain over the baseline was 0.009, with an interval from -0.059 to +0.078, so we cannot say that the model beat a coin flip there. Over all 16 test seasons it did better, 0.6635 against 0.6929. Players who sit out, transfers, and coaches who leave are the likely reasons, and we have not tested them. The 38 games this season went well, and are far too few to change that.

## How the settings were chosen

We started from the NFL's approach, with scores only, and searched one setting at a time on the practice seasons: 88 values, in two rounds. Near the best values the score hardly moves, so we rounded them, at a cost of 0.0005.

- **The biggest finding was the summer.** Teams change far more between seasons than in the NFL.
- **Independents are not a conference.** Each season starts with every team moved 30% of the way to its conference's average. Averaging Notre Dame with the other independents made that worse.

## Every idea, against the current model

*Gain* is how much lower log loss got, in thousandths, with a 95% interval. For scale, the whole model gains about 141 over the baseline on the final check. A row for something we kept shows what happens when it is **removed**, so its gain is negative. "Null" means the interval includes zero.

### What to learn from a result

| Name | Idea | Gain, 2010-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `blowouts-12` | Count half of any margin beyond 12 points | -0.75 (-1.88 to +0.46) | -0.92 (-3.62 to +1.63) | 6 of 13 | Null |
| `blowouts-14` | Beyond 14 | -0.73 (-1.85 to +0.50) | -0.95 (-3.59 to +1.61) | 7 of 13 | Null |
| `blowouts-18` | Beyond 18 | -0.86 (-1.95 to +0.29) | -0.93 (-3.43 to +1.56) | 5 of 13 | Null |
| `blowouts-21` | Beyond 21 | -0.92 (-1.92 to +0.16) | -1.00 (-3.40 to +1.35) | 4 of 13 | Null |
| `blowouts-25` | Beyond 25 | -0.91 (-1.82 to +0.04) | -1.04 (-3.25 to +1.18) | 3 of 13 | Null |
| `blowouts-28` | Beyond 28 | -0.91 (-1.68 to -0.12) | -0.96 (-2.96 to +0.99) | 2 of 13 | Worse |
| `blowouts-35` | Beyond 35 | -0.59 (-1.15 to -0.05) | -0.24 (-1.60 to +1.09) | 4 of 13 | Worse |
| `blowouts-cap-28` | Ignore everything beyond 28 | -4.03 (-5.74 to -2.22) | -3.82 (-8.21 to +0.50) | 2 of 13 | **Worse:** blowouts carry real information here |
| `margin-per-point` | Shrink margins in high-scoring games | +0.15 (-0.99 to +1.30) | -0.36 (-2.98 to +2.31) | 8 of 13 | Null |
| `noise-pace` | More luck in high-scoring games | -0.15 (-0.86 to +0.56) | -0.06 (-1.89 to +1.74) | 6 of 13 | Null |

### Conferences

| Name | Idea | Gain, 2010-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `no-conferences` | Move every team toward the average of all teams each summer, not its conference's | -4.81 (-7.30 to -2.41) | -6.62 (-13.60 to -0.14) | 1 of 13 | **Kept conferences** |
| `independents-together` | Treat independents as one conference | -1.00 (-1.86 to -0.24) | -1.90 (-5.59 to +0.71) | 3 of 13 | Worse, so each stands alone |
| `league-shock` | Whole conferences can rise or fall together | -0.34 (-0.66 to -0.04) | -0.22 (-0.90 to +0.46) | 1 of 13 | Worse |

### Home advantage and time of year

| Name | Idea | Gain, 2010-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `home-edge-30` | Each team has its own, trusted after 30 games | -0.67 (-1.61 to +0.31) | -0.09 (-1.78 to +1.54) | 4 of 13 | Null |
| `home-edge-200` | After 200 games | +0.05 (-0.17 to +0.26) | +0.13 (-0.26 to +0.51) | 8 of 13 | Null |
| `home-in-league` | A different home advantage in conference games | +0.06 (-0.35 to +0.48) | -0.32 (-1.08 to +0.48) | 7 of 13 | Null |
| `home-early` | A different home advantage from November on | -0.04 (-0.15 to +0.08) | -0.17 (-0.41 to +0.07) | 8 of 13 | Null |
| `bye` | Coming off a week without a game | +0.12 (-0.18 to +0.42) | +0.50 (-0.53 to +1.50) | 7 of 13 | Null |
| `rest-days` | Days since each team last played, up to a week | -0.06 (-0.24 to +0.12) | +0.07 (-0.38 to +0.53) | 4 of 13 | Null |
| `postseason` | Trust ratings more or less in the postseason | +0.19 (-0.20 to +0.61) | -0.10 (-1.05 to +0.97) | 8 of 13 | Null |
| `early-drift-3x` | Teams change 3 times faster in the first 45 days | +0.10 (-0.31 to +0.50) | -0.28 (-1.02 to +0.46) | 8 of 13 | Null |
| `early-drift-6x` | 6 times faster | -0.21 (-1.13 to +0.65) | -0.95 (-2.60 to +0.70) | 5 of 13 | Null |

A separate home advantage for playoff games on campus cannot be tested yet: there were almost none before 2024.

### From ratings to a probability

| Name | Idea | Gain, 2010-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `fit-3-seasons` | Fit the weights on 3 seasons, not 10 | +0.14 (-0.52 to +0.77) | +0.79 (-0.60 to +2.21) | 8 of 13 | Null |
| `fit-5-seasons` | On 5 | +0.18 (-0.26 to +0.61) | +0.96 (-0.06 to +1.98) | 7 of 13 | Null, and the best recent lead |
| `fit-all-seasons` | On every season | -0.00 (-0.31 to +0.30) | -0.02 (-0.88 to +0.84) | 7 of 13 | Null |
| `favorites-curve` | Let heavy favorites follow a different curve | +0.44 (-0.20 to +1.06) | -0.17 (-1.91 to +1.61) | 10 of 13 | Null, though 10 of 13 seasons improved |

### Basic settings

| Name | Idea | Gain, 2010-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `less-summer` | Less change over the summer | -0.53 (-1.02 to +0.03) | -0.50 (-1.65 to +0.59) | 4 of 13 | Null |
| `more-summer` | More | -0.02 (-0.47 to +0.38) | +0.03 (-0.83 to +0.94) | 6 of 13 | Null |
| `less-kept` | Keep 0.65 of last season's rating, not 0.7 | -0.04 (-0.38 to +0.27) | +0.41 (-0.22 to +1.06) | 8 of 13 | Null |
| `more-kept` | 0.75 | -0.15 (-0.46 to +0.17) | -0.56 (-1.21 to +0.05) | 4 of 13 | Null |
| `less-drift` | Half the daily drift | -0.18 (-0.43 to +0.08) | -0.10 (-0.70 to +0.44) | 4 of 13 | Null |
| `more-drift` | Twice the daily drift | +0.04 (-0.39 to +0.45) | -0.08 (-0.95 to +0.91) | 6 of 13 | Null |
| `football-less-noise` | 15% less luck in each result | +0.04 (-0.32 to +0.37) | +0.02 (-0.70 to +0.82) | 7 of 13 | Null |
| `football-more-noise` | 15% more | -0.26 (-0.54 to +0.06) | -0.21 (-0.89 to +0.43) | 4 of 13 | Null |
| `less-home` | Home advantage 2 points, not 2.5, when learning | +0.08 (-0.04 to +0.20) | +0.04 (-0.25 to +0.33) | 9 of 13 | Null |
| `more-home` | 3 points | -0.11 (-0.23 to +0.01) | -0.07 (-0.36 to +0.23) | 2 of 13 | Null |
| `newcomer-less` | Half the doubt about a school new to FBS | -0.12 (-0.33 to +0.09) | +0.05 (-0.55 to +0.62) | 6 of 13 | Null |
| `newcomer-more` | Twice the doubt | +0.01 (-0.19 to +0.18) | -0.07 (-0.52 to +0.43) | 7 of 13 | Null |

## How wide the ranges should be

Scaling four variances together (luck, daily drift, summer change, and new teams) changes every range and no probability.

**We first chose 0.55, by mistake.** Our first settings (1) matched how far results land from expectations, but seemed to hold 86% of season win totals, so we narrowed them until they held 80%. On 2027-01-02 we found that the win total check counted part of our doubt twice. In an invented league where settings like these are exactly right, it gave 85%.

**So we went back to 1,** and measured our error directly with `scripts/ranges.py` ([how](../docs/uncertainty.md#how-we-check-the-ranges)). This is the real error over the claimed one, in variance, with 95% intervals:

| Measured on | Scale 0.55, practice | Scale 1, practice | Scale 1, 2023-2025 |
|---|---|---|---|
| Final margins | 1.95 (1.76 to 2.12) | **1.07 (0.97 to 1.17)** | 0.98 (0.81 to 1.27) |
| Who won | 1.69 (1.46 to 1.93) | **0.93 (0.80 to 1.06)** | 1.21 (1.04 to 1.40) |

- **It agrees with other checks.** The corrected win total check holds 79% and 80%. The expected miss is now 16 to 18 points, and real misses average 16. At 0.55 it was 12 to 13.
- **Width should vary by matchup.** By margins on practice seasons, the real error was about 7 points for the best-known third of games and 9 for the least known.

**Bowls and playoffs:** on 486 practice games, squared misses were 45 points larger than the ratings' own error explains (12 to 83), and 36 larger on the later 134 (-63 to 192). We add 45 to the variance of their range. This assumes that luck is no greater in a bowl. Closing odds agree that something is different: they sit much further from our numbers in bowls (squared distance 45, against 12 in the regular season).

## Worth trying next

- **Who is missing from bowls and playoffs.** It is the clearest gap. It needs dated lists of transfers and players sitting out.
- **Returning players and transfers each summer.** This helped most in college basketball, and football changes more over the summer. The same source has returning production.
- **The quarterback.** He was worth the most in the NFL.
- **Games against smaller divisions.** We ignore them. They could say something about weak FBS teams in September.

## Ranges for clear favorites

On invented leagues, ranges for favorites above 80% held the true chance 62% of the time, not 80%. The cause was the curve: results follow the normal one, and we used the logistic one. On practice seasons the normal curve gained 0.43 (0.07 to 0.78) thousandths of log loss. Setting only the range by it held 80%. **Adopted for the range.** The probability is unchanged. [All the checks](../docs/team-ranges.md).
