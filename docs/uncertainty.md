# How to read the uncertainty

Every outcome comes with a probability and a `range_80`:

```json
{ "outcome": "LAN", "probability": 0.651, "range_80": [0.561, 0.731] }
```

Read it as: "Our best estimate is 65%. Given how unsure we are about these teams, it is likely between 56% and 73%."

**How far to trust "80%".** We build each range to hold the true probability about 80% of the time, but nobody ever sees the true probability of one game. What we can check is season win totals, and our ranges held about as many of those as they should. A second check, against closing odds, says the ranges are too wide for single games in the NFL, college football, and the NHL: [see below](#nfl-few-games-so-wider-doubt-about-teams). We have not run that check on the other leagues yet, so treat every range as a guide.

## Two kinds of uncertainty

- **Luck.** Even with perfect knowledge, a 65% team loses 35% of the time. The *probability* covers this.
- **Limited knowledge.** We may be wrong that it is 65%. The *range* covers this.

A coin flip has a probability of 50% and almost no range. A game between two teams nobody has seen might also be 50%, with a very wide range. The favorite is equally unclear in both, but new information could change the second a lot.

## Rules for using it

1. **Use the probability as the answer.** It is still the best single number. Do not swap in the low or high end, and do not average them.
2. **Report both.** Say "65%, with a likely range of 56% to 73%."
3. **Do not read the range as a forecast of the result.** A narrow range does not make a win more certain, and a wide one does not make an upset more likely.
4. **Expect misses.** The ranges are built so that about one true probability in five falls outside.
5. **A range that includes 50% means we are not sure who the better side is.** The probability still says who is more likely to win.
6. **Compare forecasts with care.** If another forecast falls inside our range, the two do not clearly disagree. If it falls outside, look for what one knows and the other does not, such as an injury. It is not proof that either is wrong.
7. **Do not treat games as independent.** If we are wrong about a team, we are wrong in the same direction in all its games. Adding up a team's games averages out luck, but not this error.

**To combine our estimate with another,** work on the log-odds scale, where `logit(p) = ln(p / (1 - p))`. Our standard deviation there is `(logit(high) - logit(low)) / 2.563`. Weight each forecast by one over its squared standard deviation. This assumes the forecasts make separate mistakes. Forecasts built on the same data do not, so the combined range will be too narrow.

## College basketball: ranges fit the matchup

Every team has a rating in points, and the model tracks how much it could be wrong about each pair of teams. A 50% estimate reaches about 14 points each way when two teams are easy to compare, and about 23 when they are not.

| Wider | Narrower |
|---|---|
| Early in the season | Late in the season |
| Teams from separate conferences | Teams that share many opponents |
| A school new to Division I | A school with a long record |
| A team that lost most of its players | A team that brought them back |
| A game weeks away | A game tomorrow |

**How it is measured.** The ratings are a Kalman filter, which updates each rating and its uncertainty together after every game.

**Does it work?** We split 59,836 test games into five equal groups, from the best-known matchups to the least known:

| Group | Typical rating error | Expected miss | Actual miss |
|---|---|---|---|
| Best known | 2.8 points | 10.6 | 11.0 |
| 2 | 3.0 | 10.7 | 11.0 |
| 3 | 3.3 | 10.8 | 11.1 |
| 4 | 3.8 | 10.9 | 11.3 |
| Least known | 4.8 | 11.3 | 11.9 |

A miss is how far the final margin was from the expected one. Most of it is luck. It grows across the groups as predicted, though every group runs 3% to 5% larger than expected.

Win totals are a stricter check. We set a range for each team's remaining regular-season wins, using the ratings on one day:

| 80% ranges for win totals | Set on opening day | Set 10 weeks in |
|---|---|---|
| Treating probabilities as exact | held 56% | held 70% |
| Including our uncertainty | held 85% | held 79% |

## NBA: every team is well known

All 30 teams play each other, so NBA ranges differ less from game to game than college ones. Near 50%, they reach about 12 points each way for the best-known matchups and 15 for the least known.

| How we counted | Set on opening day | Set 10 weeks in |
|---|---|---|
| Probabilities treated as exact | held 44% | held 58% |
| With our uncertainty | held 81% | held 77% |

These cover 330 win totals, so a few points either side of 80% could be chance. **The range does not include injury news we missed.** If a star is out and `inputs` does not name him, the true probability can fall outside it. If it does, the range does not count our doubt about what he is worth.

## NFL: few games, so wider doubt about teams

Teams play once a week, so ratings stay uncertain all season. Near 50%, ranges reach about 18 points each way for the best-known matchups and 21 for the least known.

| How we counted | Set on opening day | Set 10 weeks in |
|---|---|---|
| Probabilities treated as exact | held 61% | held 73% |
| With our uncertainty | held 78% | held 80% |

These cover 544 win totals.

**For single games, the range is probably too wide.** Closing betting odds, which are more accurate than our model, fell inside it in 97.7% of 1,374 games from 2022 to 2026, and in 97.5% of 4,587 games since 2010. If the range were right, and the odds close to the truth, that would be near 80%. The odds could share some of our mistakes, so this is strong evidence and not proof. We have not narrowed the range yet, because it held the right share of win totals. `python scripts/odds.py nfl` repeats the check.

**The range does not include doubt about the players:** how good a new quarterback is, or whether a listed player will play.

## College football: few games, and a big change each summer

Teams change a lot between seasons and play about 12 games, so ratings stay uncertain. Ranges depend on the matchup, as in college basketball: wider in September and between conferences.

| How we counted | Set on opening day | Set 10 weeks in |
|---|---|---|
| Probabilities treated as exact | held 59% | held 76% |
| With our uncertainty | held 80% | held 81% |

These cover 2,054 win totals. We set the width on 2010-2022, which are most of these seasons, so this is not a fully clean test.

**For single games, the range is probably too wide.** Closing odds fell inside it in 96% of 2,342 games. **It does not cover who plays in a bowl,** so trust it less there.

## NHL: every team is well known

Ratings are in goals. Near 50%, ranges reach about 8 points each way.

| How we counted | Set on opening day | Set 10 weeks in |
|---|---|---|
| Probabilities treated as exact | held 56% | held 68% |
| With our uncertainty | held 79% | held 80% |

These cover 404 win totals. We set the width on 2014-2022, where it held 80% of them on average over four dates. On 2023-2026, the same four dates averaged 80% too, from 75% to 84%. We had already seen on all these seasons that wider ranges held too much, so this is not a fully clean test.

**For single games, the range may still be too wide.** Closing odds fell inside it in 132 of 133 games, as in the NFL. That is a small sample, and the odds could share some of our mistakes. It does not include doubt about goalies or injuries.

## Baseball: ranges depend on the date

- **The date.** From August on, ratings are more wrong about teams, perhaps because of trades at the end of July. A 50% estimate reaches about 9 points each way in April and 10 in August.
- **Unnamed starters.** A small effect.
- **How even the game is.** Ranges are widest near 50%.

**It does not depend on which teams are playing.** Two baseball games on the same day with the same probability get the same range. Do not tell a user that one baseball matchup is better understood than another because of its teams.

### How it is measured

One game cannot show how wrong a probability was. Many can. If a team keeps winning more than predicted, those misses share a cause: we have the team wrong. So we take pairs of a team's games from the same month, multiply their misses, and average. Luck cancels out, and what remains is the variance of our error about teams. Pairs of starts by the same pitcher give the error about pitchers.

Daily updates would hide these shared misses, so we hold the ratings still from the start of each month while measuring. Real predictions use fresher ratings, so ranges may be slightly wide.

For the default baseball model, on the log-odds scale:

| Source | Variance |
|---|---|
| Each team, through July | 0.025 |
| Each team, from August on | 0.039 |
| Each named starter | 0.012 |
| Each unnamed starter | 0.014 |

Wins set the overall size. Hits, walks, and home runs set the difference between the two parts of the season, because they show a team's level with much less luck.

A prediction adds up both teams and both starters. The range is the probability's log-odds plus or minus 1.28 standard deviations.

### Does it work?

The true probability of a game is never seen, so ranges cannot be checked one game at a time. Win totals can. Using only earlier seasons, we predicted a range for each team's wins in each month, 2,070 totals from 2015 to 2026:

| 80% ranges for win totals | Held the real total |
|---|---|
| Treating probabilities as exact | 77% |
| Including our uncertainty | 81% |

One month is mostly luck, so this is a weaker check than a full season would be.

## What it does not cover

- **One-game surprises.** Both methods find errors that last across games. A star resting tonight is not in the range. If you know of one, say so separately.
- **Its own error.** The variances are estimates too. For baseball, they are measured on the last 10 seasons. In invented leagues with a known answer, the method came within a few percent at the sizes above. It runs low if the real errors are much larger.
