# NBA experiments

Every idea we tried for the NBA model, including the ones that failed. Read this before you test an idea, and add yours when you are done, whatever it found.

**Last run:** 2026-12-31, on `nba-team-ratings` 0.1.0.

## How we test an idea

The method is the same as for [college basketball](cbb.md#how-we-test-an-idea), with these seasons:

- **Practice:** 2008-2022, 19,153 games. The code never loads later ones while you develop.
- **Final check:** 2023-2026, 5,282 games. We scored them once, for the finished model, so they are now used up. The live record is the next clean test.

We started from the college model's design. A search over about 150 combinations then set the nine basic numbers, by how well they predicted margins on the practice seasons. After that we tried the 39 ideas below.

```bash
python experiments/run.py nba rest     # rerun any idea whose name starts with "rest"
```

This needs a free [BALLDONTLIE](https://www.balldontlie.io) key, saved as `BALLDONTLIE_API_KEY`. The first download takes over an hour, because the free plan allows five requests a minute. The `players`, `stale`, and `out` ideas need player stats, which are in our private archive: run the "NBA player test" workflow.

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

### Who is playing

**Run 2026-12-30.** Player box scores, from BALLDONTLIE's paid plan, turn each lineup into points: usual minutes times skill, both from earlier games. See [nba_players.py](nba_players.py). These rate a whole lineup. The live model uses a simpler version: see [telling the model who is out](#telling-the-model-who-is-out).

- **`played`** uses everyone who got into the game. That is hindsight, so treat it as a best case.
- **`listed`** adds players who were listed in the box score but did not play. It is hindsight too, and a list can include injured players, so it is not a clean "known at tip-off" test.
- **`last`** assumes the players from a team's last game play again, and `last-three` anyone from its last three. Neither needs hindsight.
- **The size** is how many points a better player is worth: a third, two thirds, all, or 4/3 of 0.15 points a minute for a player twice as good as average, over an average one.

| Name | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|
| `players-played-third` | +5.46 (+4.68 to +6.27) | +7.64 (+5.57 to +9.91) | 15 of 15 | Clear help, with hindsight |
| `players-played-two-thirds` | +7.97 (+6.50 to +9.52) | +11.89 (+7.93 to +16.15) | 15 of 15 | Clear help, with hindsight. Fits margins best |
| `players-played-full` | +8.05 (+5.98 to +10.26) | +13.24 (+7.73 to +19.10) | 15 of 15 | Clear help, with hindsight |
| `players-played-more` | +6.40 (+3.83 to +9.19) | +12.54 (+5.75 to +19.64) | 13 of 15 | Too much |
| `players-listed-third` | +3.04 (+2.40 to +3.68) | +5.25 (+3.55 to +7.03) | 15 of 15 | Help, with hindsight |
| `players-listed-two-thirds` | +4.22 (+3.00 to +5.46) | +8.06 (+4.79 to +11.47) | 14 of 15 | Help, with hindsight |
| `players-listed-full` | +3.85 (+2.10 to +5.65) | +8.81 (+4.09 to +13.67) | 12 of 15 | Help, with hindsight |
| `players-listed-more` | +2.34 (+0.19 to +4.61) | +8.03 (+2.08 to +14.11) | 11 of 15 | Too much |
| `players-last-third` | +3.18 (+2.40 to +3.99) | +3.91 (+1.98 to +5.96) | 14 of 15 | **Clear help, no hindsight** |
| `players-last-two-thirds` | +3.52 (+2.02 to +5.07) | +4.56 (+0.87 to +8.53) | 13 of 15 | **Clear help, no hindsight.** The best of these |
| `players-last-full` | +1.72 (-0.42 to +3.88) | +2.86 (-2.45 to +8.50) | 10 of 15 | Null |
| `players-last-more` | -1.42 (-4.05 to +1.26) | -0.16 (-6.96 to +6.88) | 7 of 15 | Null |
| `players-last-three-third` | +2.23 (+1.64 to +2.82) | +2.46 (+1.04 to +3.98) | 14 of 15 | Help, less than `last` |
| `players-last-three-two-thirds` | +2.70 (+1.58 to +3.82) | +3.07 (+0.31 to +5.95) | 14 of 15 | Help, less than `last` |
| `players-last-three-full` | +1.78 (+0.17 to +3.41) | +2.25 (-1.75 to +6.40) | 12 of 15 | Small help |
| `players-last-three-more` | -0.14 (-2.18 to +1.97) | +0.46 (-4.48 to +5.63) | 8 of 15 | Null |
| `players-played-no-deep-bench` | +5.41 (+2.93 to +8.00) | +11.55 (+5.41 to +18.17) | 11 of 15 | Worse than counting anyone who usually plays 10 minutes |
| `players-played-everyone` | +8.53 (+6.47 to +10.68) | +12.39 (+6.94 to +18.18) | 15 of 15 | Like 10 minutes, but deep reserves can leak a blowout |
| `players-played-trust-sooner` | +7.77 (+5.65 to +10.05) | +12.97 (+7.17 to +19.06) | 14 of 15 | No real difference |
| `players-played-trust-later` | +8.37 (+6.38 to +10.48) | +13.47 (+8.33 to +19.06) | 15 of 15 | No real difference |
| `players-played-longer-memory` | +7.79 (+5.72 to +9.97) | +13.14 (+7.62 to +18.92) | 15 of 15 | No real difference |
| `players-played-shorter-memory` | +7.75 (+5.77 to +9.88) | +12.68 (+7.54 to +18.47) | 14 of 15 | No real difference |

**How fast the stats go stale.** These know who played, at the two-thirds size, but learn skill and usual minutes only now and then, as if we bought the stats that rarely. Compare them with `players-played-two-thirds`.

| Name | Stats learned | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better |
|---|---|---|---|---|
| `stale-month` | Every 30 days | +7.49 (+5.89 to +9.02) | +11.98 (+7.95 to +16.31) | 15 of 15 |
| `stale-two-months` | Every 60 days | +7.37 (+5.72 to +8.96) | +11.53 (+7.45 to +15.87) | 14 of 15 |
| `stale-three-months` | Every 90 days | +7.33 (+5.70 to +8.94) | +11.01 (+6.92 to +15.44) | 14 of 15 |
| `stale-yearly` | Each summer | +7.96 (+6.35 to +9.63) | +11.38 (+7.27 to +15.74) | 15 of 15 |

Stale stats cost at most 0.6, and once a year did as well as daily, **but only because the ratings learn from each day's lineups here.** Without that, stale stats cost more: see `out-stats-yearly` below. Players with no stats yet, such as rookies, count for nothing until the next update. This still needs to know who is playing today.

**What this says:** knowing the players helps more than any tweak to scores did.

**The data is sound.** In all 20 seasons from 2003 to 2022, both teams had stats in every game, and player points matched the final score for at least 99.5% of teams. Before 2003, the weak spot is 1985, where 87% matched.

### Telling the model who is out

**Run 2026-12-31.** The live model takes the names of players who are out, and subtracts what each is worth: usual minutes, times how much better than a spare player he is, times a set number of points. The ratings themselves still learn from final scores only. Later that day we also began reading the source's current injury list each morning, so the model no longer waits to be told.

Each test counts a regular who missed the game as if someone had told us. **That is hindsight:** real injury news is less complete, and some players are ruled out late. A regular usually plays 20 minutes and has played for the team this season. These started at 0.10 points a minute.

| Name | Gain, 2008-2022 | Gain, 2020-2022 | Seasons better | Result |
|---|---|---|---|---|
| `out-within-1` | +2.10 (+1.04 to +3.22) | +5.30 (+2.31 to +8.54) | 13 of 15 | Only the first game missed. Too few |
| `out-within-3` | +3.72 (+2.32 to +5.21) | +7.95 (+4.32 to +12.05) | 13 of 15 | Help |
| `out-within-5` | +4.16 (+2.63 to +5.80) | +8.83 (+4.87 to +13.22) | 14 of 15 | Help |
| `out-within-10` | +4.89 (+3.18 to +6.62) | +8.49 (+4.16 to +12.98) | 14 of 15 | **Kept: stop counting a man after 10 missed games** |
| `out-within-20` | +4.37 (+2.44 to +6.30) | +8.48 (+3.78 to +13.28) | 14 of 15 | Help |
| `out-within-100` | +3.82 (+1.78 to +5.82) | +9.22 (+4.18 to +14.44) | 14 of 15 | Help, less than stopping at 10 |
| `out-worth-half` | +4.16 (+3.29 to +5.06) | +6.46 (+4.20 to +8.78) | 15 of 15 | 0.05 points a minute |
| `out-worth-less` | +4.94 (+3.65 to +6.26) | +8.03 (+4.70 to +11.46) | 15 of 15 | **Kept: 0.075 points a minute** |
| `out-worth-more` | +2.66 (+0.20 to +5.06) | +6.69 (+0.38 to +13.17) | 11 of 15 | 0.15. Too much |
| `out-worth-double` | -1.56 (-4.61 to +1.37) | +2.49 (-5.28 to +10.38) | 8 of 15 | 0.20. Too much |
| `out-cover-some` | +4.70 (+3.37 to +6.05) | +7.46 (+4.05 to +11.07) | 15 of 15 | His replacement is halfway to average. No better |
| `out-cover-some-more` | +4.19 (+2.28 to +6.12) | +7.33 (+2.34 to +12.57) | 13 of 15 | The same, at 0.15. No better |
| `out-cover-average` | +4.09 (+2.69 to +5.52) | +6.62 (+2.70 to +10.62) | 14 of 15 | His replacement is average, at 0.15. No better |
| `out-cover-average-more` | +3.46 (+1.62 to +5.34) | +5.99 (+0.83 to +11.24) | 13 of 15 | The same, at 0.20. No better |
| `out-stats-monthly` | +4.49 (+2.74 to +6.19) | +8.22 (+3.75 to +12.80) | 12 of 15 | Player stats bought every 30 days |
| `out-stats-quarterly` | +3.55 (+1.74 to +5.29) | +6.93 (+2.52 to +11.46) | 12 of 15 | Every 90 days |
| `out-stats-yearly` | +2.52 (+0.69 to +4.29) | +5.89 (+1.28 to +10.61) | 12 of 15 | Each summer. About half the gain |
| `out-with-returns` | +4.79 (+3.09 to +6.50) | +8.47 (+4.14 to +13.01) | 13 of 15 | Also add points when a man returns after 10 games. Null |
| `out-rotation-10` | +3.54 (+1.86 to +5.25) | +7.62 (+3.18 to +12.21) | 12 of 15 | Count anyone who usually plays 10 minutes, not 20. Worse |
| `out-rotation-15` | +4.18 (+2.45 to +5.92) | +8.09 (+3.69 to +12.61) | 12 of 15 | 15 minutes. Worse |
| `out-rotation-25` | +4.96 (+3.29 to +6.62) | +8.87 (+4.61 to +13.33) | 13 of 15 | 25 minutes. No real difference |
| `out-tracked` | +5.74 (+3.98 to +7.52) | +10.33 (+6.09 to +14.88) | 14 of 15 | Ratings also learn who missed every past game, which needs box scores daily |
| `out-tracked-more` | +3.85 (+1.38 to +6.39) | +9.47 (+3.58 to +15.74) | 11 of 15 | The same, at 0.15 |

We first ran the limits on missed games and `out-worth` counting players from 10 minutes. The pattern was the same.

**The final check.** We scored the finished version, with 0.075 points a minute, once on 2023-2026. The model already used those seasons, so this is not a clean test. The weights are the live model's, fitted without knowing who is out.

| Player stats | Gain, 2008-2022 | Gain, 2023-2026 | Share of the way to betting odds, 2023-2026 |
|---|---|---|---|
| Nobody says who is out | 0 | 0 | 77% |
| Always up to date | +4.9 (+3.6 to +6.2) | +6.7 (+3.8 to +9.4) | 85% |
| Up to 30 days old | +4.6 (+3.3 to +5.9) | +6.5 (+3.6 to +9.2) | 84% |
| Learned each summer | +3.2 (+1.9 to +4.6) | +4.9 (+1.9 to +7.7) | 83% |

**What the score-based ideas say:** scores alone have little left to give. Almost everything we added on top was null.

## Traps in the data

- **Neutral sites are not marked.** We correct the 2020 bubble and the NBA Cup's final rounds from the 2025-26 season on. Earlier Cup games and regular-season games abroad count as home games.
- **Old teams carry today's names.** The Seattle SuperSonics are listed as the Oklahoma City Thunder.
- **A few games have tied scores,** which cannot happen. We drop them.

## Not tried yet

- **What was known before each game.** Our tests know who missed it. A fair test needs dated injury reports.
- **Whole lineups in the live model.** `players-played` gains about 3 more than naming who is out, but needs box scores every day.
- **Better measures of a player** than Game Score, which mostly sees offense.
- **Separate offense and defense ratings.**
- **Scores without overtime.** A game that went to overtime was close, whatever the final margin says.
- **Travel distance.**
