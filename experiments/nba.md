# NBA experiments

Every idea we tried for the NBA model, including the ones that failed. Read this before you test an idea, and add yours when you are done, whatever it found.

**Last run:** 2026-12-28, on `nba-team-ratings` 0.1.0.

## How we test an idea

The method is the same as for [college basketball](cbb.md#how-we-test-an-idea), with these seasons:

- **Practice:** 2008-2022, 19,153 games. The code never loads later ones while you develop.
- **Final check:** 2023-2026, 5,282 games. We scored them once, for the finished model, so they are now used up. The live record is the next clean test.

We started from the college model's design. A search over about 150 combinations then set the nine basic numbers, by how well they predicted margins on the practice seasons. After that we tried the 39 ideas below.

```bash
python experiments/basketball.py nba rest     # rerun any idea whose name starts with "rest"
```

This needs a free [BALLDONTLIE](https://www.balldontlie.io) key, saved as `BALLDONTLIE_API_KEY`. The first download takes over an hour, because the free plan allows five requests a minute.

## The final check

On 2023-2026, log loss was 0.6138, against 0.6865 for the home win rate.

## Every idea, against the current model

*Gain* is how much lower log loss got, in thousandths, with a 95% interval. For scale, the whole model gains about 68 over the baseline. A row for something we kept shows what happens when it is **removed**, so its gain is negative.

### Tired legs

| Name | Idea | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `no-tired` | Ignore who played the night before | -1.39 (-2.28 to -0.51) | -1.81 (-3.67 to -0.05) | 4 of 15 | Kept: costs a team about 1.8 points |
| `less-tired` | Worth 1 point, not 1.8 | -0.08 (-0.44 to +0.28) | -0.39 (-1.17 to +0.35) | 9 of 15 | Null |
| `more-tired` | Worth 2.5 points | -0.61 (-0.95 to -0.25) | -0.11 (-0.85 to +0.66) | 6 of 15 | Worse |
| `rest-advantage` | Also count longer rest, up to 4 days | -0.05 (-0.22 to +0.13) | +0.03 (-0.01 to +0.06) | 9 of 15 | Null |
| `rest-days` | Days since each team last played, up to a week | -0.11 (-0.30 to +0.07) | +0.01 (-0.13 to +0.16) | 8 of 15 | Null |
| `third-game-in-four-nights` | Also count a third game in four nights | -0.08 (-0.20 to +0.03) | +0.00 (-0.29 to +0.29) | 6 of 15 | Null |

### Time of year

| Name | Idea | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `playoff-home` | A different home advantage in the postseason | -0.05 (-0.30 to +0.18) | -0.01 (-0.24 to +0.22) | 8 of 15 | Null |
| `postseason` | Treat postseason games differently | -0.05 (-0.21 to +0.10) | +0.06 (-0.45 to +0.56) | 7 of 15 | Null |
| `late-season` | Trust ratings less in April and May | -0.09 (-0.35 to +0.19) | -0.44 (-1.23 to +0.40) | 9 of 15 | Null |
| `trades` | Less certainty about every team after the trade deadline | -0.26 (-0.57 to +0.08) | +0.24 (-0.50 to +1.05) | 5 of 15 | Null |
| `trades-more` | Much less certainty | -1.07 (-1.72 to -0.37) | +0.01 (-1.56 to +1.69) | 2 of 15 | Worse |
| `home-early` | A different home advantage in November and December | -0.19 (-0.43 to +0.05) | -0.05 (-0.31 to +0.22) | 4 of 15 | Null |

### How sure we are

| Name | Idea | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `early-drift-3x` | Teams change 3 times faster in the first 45 days | -0.37 (-0.65 to -0.09) | -0.29 (-0.91 to +0.33) | 2 of 15 | Worse |
| `early-drift-6x` | 6 times faster | -1.06 (-1.61 to -0.48) | -0.92 (-2.16 to +0.30) | 2 of 15 | Worse |
| `noise-recent` | Size of luck measured on the last three seasons | +0.17 (-0.08 to +0.42) | +0.60 (-0.25 to +1.47) | 11 of 15 | Null for probability, but margins fit better. Worth another look |
| `noise-pace` | More luck in high-scoring games | -0.12 (-0.26 to +0.02) | +0.14 (-0.14 to +0.41) | 5 of 15 | Null |
| `league-shock` | Whole conferences rise or fall together | +0.00 (-0.00 to +0.00) | +0.00 (-0.00 to +0.00) | 6 of 15 | Does nothing here: we treat the NBA as one group |

### Home advantage

| Name | Idea | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `same-home-edge` | Same home advantage for every team | -0.98 (-1.69 to -0.21) | -2.38 (-3.98 to -0.71) | 5 of 15 | Kept: some courts are harder |
| `home-edge-30` | Trust a team's own home edge after 30 games, not 40 | -0.09 (-0.20 to +0.01) | +0.07 (-0.16 to +0.29) | 7 of 15 | Null |
| `home-edge-200` | After 200 games | -0.32 (-0.78 to +0.19) | -1.21 (-2.25 to -0.14) | 5 of 15 | Null, and worse lately |

### What to learn from a result

| Name | Idea | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `blowouts-12` | Count half of any margin beyond 12 points | +0.07 (-0.35 to +0.52) | +0.52 (-0.50 to +1.57) | 8 of 15 | Null |
| `blowouts-18` | Beyond 18 | +0.17 (-0.14 to +0.48) | +0.45 (-0.31 to +1.20) | 9 of 15 | Null |
| `blowouts-25` | Beyond 25 | +0.16 (-0.03 to +0.35) | +0.29 (-0.23 to +0.79) | 9 of 15 | Null |
| `recent-noise-and-blowouts` | `noise-recent` and `blowouts-25` together | +0.32 (+0.00 to +0.62) | +0.82 (-0.19 to +1.91) | 12 of 15 | **Small help, left out** |
| `margin-per-point` | Shrink margins in high-scoring games | +0.02 (-0.16 to +0.19) | +0.31 (-0.06 to +0.71) | 9 of 15 | Null |

### From ratings to a probability

| Name | Idea | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `fit-3-seasons` | Fit the weights on 3 seasons, not 5 | +0.05 (-0.15 to +0.26) | +0.49 (-0.10 to +1.08) | 8 of 15 | Null |
| `fit-10-seasons` | On 10 seasons | -0.28 (-0.50 to -0.04) | -1.06 (-1.93 to -0.25) | 5 of 15 | Kept 5: home advantage has been shrinking |
| `fit-all-seasons` | On every season | -0.46 (-0.75 to -0.15) | -2.09 (-3.47 to -0.82) | 5 of 15 | Worse |
| `favorites-curve` | Let heavy favorites follow a different curve | -0.09 (-0.19 to +0.02) | -0.21 (-0.61 to +0.15) | 5 of 15 | Null |

### Basic settings

| Name | Idea | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|---|
| `less-summer` | Summer variance 4.5, not 6 | +0.00 (-0.14 to +0.15) | -0.05 (-0.39 to +0.26) | 9 of 15 | Null |
| `more-summer` | 7.5 | -0.08 (-0.20 to +0.04) | -0.04 (-0.30 to +0.24) | 6 of 15 | Null |
| `less-kept` | Keep 0.6 of last season's rating, not 0.65 | -0.11 (-0.20 to -0.01) | +0.12 (-0.08 to +0.33) | 3 of 15 | Worse, slightly |
| `more-kept` | 0.7 | +0.06 (-0.03 to +0.15) | -0.14 (-0.34 to +0.05) | 9 of 15 | Null |
| `less-drift` | Daily drift 0.02, not 0.04 | -0.12 (-0.43 to +0.17) | -0.51 (-1.28 to +0.25) | 7 of 15 | Null |
| `more-drift` | 0.08 | -0.46 (-0.85 to -0.05) | -0.01 (-1.01 to +0.98) | 4 of 15 | Worse |
| `less-noise` | Luck variance 143, not 148 | -0.01 (-0.04 to +0.01) | +0.01 (-0.05 to +0.09) | 5 of 15 | Null |
| `more-noise` | 153 | +0.01 (-0.02 to +0.04) | -0.02 (-0.09 to +0.05) | 10 of 15 | Null |
| `less-home` | Home advantage 1.8 points, not 2.3 | +0.04 (-0.00 to +0.08) | +0.11 (+0.02 to +0.20) | 9 of 15 | Null |
| `more-home` | 2.8 | -0.05 (-0.09 to -0.01) | -0.12 (-0.21 to -0.03) | 6 of 15 | Worse, slightly |

**What this says:** scores alone have little left to give. Almost everything we added on top was null. The next gain should come from knowing who is playing.

## Traps in the data

- **Neutral sites are not marked.** We correct the 2020 bubble and the NBA Cup's final rounds from the 2025-26 season on. Earlier Cup games and regular-season games abroad count as home games.
- **Old teams carry today's names.** The Seattle SuperSonics are listed as the Oklahoma City Thunder.
- **A few games have tied scores,** which cannot happen. We drop them.

## Not tried yet

- **Injuries and rest.** A missing star is probably the biggest thing the model does not know. BALLDONTLIE's paid plan lists current injuries. Testing this fairly needs a record of who was known to be out before each past game.
- **Ratings built from players,** so that trades, signings, and the draft count at once.
- **Separate offense and defense ratings.**
- **Scores without overtime.** A game that went to overtime was close, whatever the final margin says.
- **Travel distance.**
