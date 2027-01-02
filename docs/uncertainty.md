# How to read the uncertainty

Every outcome comes with a probability and a `range_80`:

```json
{ "outcome": "LAN", "probability": 0.651, "range_80": [0.561, 0.731] }
```

Read it as: "Our best estimate is 65%. Given how unsure we are about these teams, it is likely between 56% and 73%."

**How far to trust "80%".** We build each range to hold the true probability about 80% of the time. Nobody ever sees the true probability of one game, but [two checks over many games](#how-we-check-the-ranges) say the basketball and football ranges are about right on average. On invented leagues, where we know the truth, team sports' ranges hold it 76% to 82% of the time ([details](team-ranges.md)). Tennis ranges are about right too, or a little narrow ([details](tennis-ranges.md)). The NHL's may be somewhat too wide. Treat every range as a guide.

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

Every team has a rating in points, and the model tracks how much it could be wrong about each pair of teams. A 50% estimate reaches about 13 points each way when two teams are easy to compare, and about 22 when they are not.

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

Win totals are a second check. We set a range for each team's remaining regular-season wins, using the ratings on one day:

| 80% ranges for win totals | Set on opening day | Set 10 weeks in |
|---|---|---|
| Treating probabilities as exact | held 56% | held 70% |
| Including our uncertainty | held 80% | held 78% |

## How we check the ranges

**One game cannot show how wrong we were,** because most of any miss is luck. But if we have a team wrong, its later games miss in the same direction. So we take a game's miss, multiply it by the misses in both teams' games over the next two weeks (four in football and tennis), and average over thousands of pairs. Every miss is judged by what we knew before the first game. Luck averages out, and what is left is our real error about teams. We compare that with the error the range claims:

| League | Real error over claimed, practice seasons | Later seasons | Verdict |
|---|---|---|---|
| College basketball | 1.09 (1.03 to 1.14) | 1.18 (1.12 to 1.28) | About right |
| NBA | 1.17 (1.02 to 1.32) | 1.86 (1.38 to 2.34) | About right, perhaps too narrow lately |
| NFL | 0.91 (0.72 to 1.09) | 0.78 (0.45 to 1.07) | About right |
| College football | 1.07 (0.97 to 1.17) | 0.98 (0.81 to 1.27) | About right, after we widened it |
| Men's tennis | 1.06 (0.95 to 1.16) | 1.06 (0.96 to 1.13) | About right |
| Women's tennis | 1.03 (0.96 to 1.10) | 0.98 (0.80 to 1.12) | About right, after we widened it |
| NHL | 0.56 (0.44 to 0.69) | 0.95 (0.68 to 1.18) | Too wide in older seasons, right in recent ones |

These compare variances, so 1 is right, and 2 means the range should be about 1.4 times as wide. Brackets are 95% intervals. The same test on who won, not by how much, agrees within its wider margins. The seasons are in each league's `models.py`. `python scripts/ranges.py nfl` repeats it, and `tests/test_ranges.py` shows that it finds the right answer in an invented league.

**Closing odds are not the truth.** They fall inside our ranges more than 80% of the time: 95% in college basketball, 97% in the NFL, and 99% in college football and the NHL, but 78% in the NBA. We used to read that as a sign that ranges were too wide. It is not, because the odds do not know how good teams are either. By the same test, they carry about half as much error about teams as we do in the NBA, and about 75% to 85% as much in college basketball and football (too few NHL games to say). Much of it is the same error. So odds should land inside more often than the truth does. No range is set by them.

## NBA: every team is well known

All 30 teams play each other, so NBA ranges differ less from game to game than college ones. Near 50%, they reach about 12 points each way for the best-known matchups and 15 for the least known.

| How we counted | Set on opening day | Set 10 weeks in |
|---|---|---|
| Probabilities treated as exact | held 44% | held 58% |
| With our uncertainty | held 78% | held 74% |

These cover 330 win totals, so a few points either side of 80% could be chance. **The range does not include injury news we missed.** If a star is out and `inputs` does not name him, the true probability can fall outside it. If it does, the range does not count our doubt about what he is worth. That may be why real errors since 2023, tested without injuries, ran larger than claimed. Playoff games also miss by more than the range allows for, and we cannot yet tell how much of that is luck.

## NFL: few games, so wider doubt about teams

Teams play once a week, so ratings stay uncertain all season. Near 50%, ranges reach about 18 points each way for the best-known matchups and 21 for the least known.

| How we counted | Set on opening day | Set 10 weeks in |
|---|---|---|
| Probabilities treated as exact | held 60% | held 73% |
| With our uncertainty | held 74% | held 78% |

These cover 544 win totals.

**The range does not include doubt about the players:** how good a new quarterback is, or whether a listed player will play.

## College sports: clear favorites

College ranges follow the normal curve, because results do. So the range around a clear favorite leans toward a higher chance: 82% comes with about 54% to 97%. For everyone else, this changes little. [Why](team-ranges.md#the-problem-we-did-find-clear-favorites).

## College football: few games, and a big change each summer

Teams change a lot between seasons and play about 12 games, so these are our widest ranges. Near 50%, they reach about 22 points each way for the best-known matchups and 32 for the least known: wider in September and between conferences.

| How we counted | Set on opening day | Set 10 weeks in |
|---|---|---|
| Probabilities treated as exact | held 59% | held 76% |
| With our uncertainty | held 79% | held 80% |

These cover 2,054 win totals. On 2027-01-02 we made the ranges about a third wider, because the real error was nearly twice what they claimed (in variance). No probability changed. [The log](../experiments/cfb.md#how-wide-the-ranges-should-be) has the details.

**Bowls and playoffs get wider ranges still,** about 31 points each way near 50%. We miss them by more than the ratings explain, and the model does not know who plays. Any game from December 14 through January counts as one.

## NHL: every team is well known

Ratings are in goals. Near 50%, ranges reach about 8 points each way.

| How we counted | Set on opening day | Set 10 weeks in |
|---|---|---|
| Probabilities treated as exact | held 56% | held 68% |
| With our uncertainty | held 78% | held 79% |

These cover 404 win totals.

**The range may be too wide.** In 2014-2022, the real error was about half of what it claims, in variance. In 2023-2026, it was about what it claims. Narrowing it would have made recent ranges too narrow, so we left it. It does not include doubt about goalies or injuries.

## Tennis: ranges fit the players

Each player has their own doubt, which grows with every day they do not play. So a range is narrow for two regulars who met on hard courts last month, and wide for a newcomer, someone back from a long break, or a surface a player has hardly seen. The typical men's range is 35 points wide, from 31 for the third of matches we know best to 42 for the third we know least. For the women it is 39, from 35 to 48.

**Treat them as roughly 80%.** On invented tours, where we know the truth, they hold it about 80% of the time, or 70% to 78% if players change more suddenly or luck is wilder than we assume. After a break of over 60 days they are too narrow, and the player is often a little worse than we say. They leave out doubt about injuries, about a surface you did not name, and about results we never see, such as Challenger events. [All the checks](tennis-ranges.md).

**Closing odds** fell inside our range in 95% of the men's Grand Slam matches we checked, and 98% of the women's.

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
