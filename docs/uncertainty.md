# How to read the uncertainty

Every outcome comes with a probability and a `range_80`:

```json
{ "outcome": "LAN", "probability": 0.651, "range_80": [0.543, 0.745] }
```

Read it as: "Our best estimate is 65%. Given how wrong our view of these teams and pitchers usually is, there is about an 80% chance that the true probability is between 54% and 75%."

## Two kinds of uncertainty

- **Luck.** Even with perfect knowledge, a 65% team loses 35% of the time. The *probability* covers this.
- **Limited knowledge.** We may be wrong that it is 65%. The *range* covers this.

A coin flip has a probability of 50% and almost no range. A game between two teams nobody has seen might also be 50%, with a very wide range. The favorite is equally unclear in both, but new information could change the second a lot.

## Rules for using it

1. **Use the probability as the answer.** It is still the best single number. Do not swap in the low or high end, and do not average them.
2. **Report both.** Say "65%, with a likely range of 54% to 75%."
3. **Do not read the range as a forecast of the result.** A narrow range does not make a win more certain, and a wide one does not make an upset more likely.
4. **Expect misses.** About one true probability in five falls outside its 80% range.
5. **A range that includes 50% means we are not sure who the better side is.** The probability still says who is more likely to win.
6. **Compare forecasts with care.** If another forecast falls inside our range, the two do not clearly disagree. If it falls outside, look for what one knows and the other does not, such as an injury. It is not proof that either is wrong.
7. **Do not treat games as independent.** If we are wrong about a team, we are wrong in the same direction in all its games. Adding up a team's games averages out luck, but not this error.

**To combine our estimate with another,** work on the log-odds scale, where `logit(p) = ln(p / (1 - p))`. Our standard deviation there is `(logit(high) - logit(low)) / 2.563`. Weight each forecast by one over its squared standard deviation. This assumes the forecasts make separate mistakes. Forecasts built on the same data do not, so the combined range will be too narrow.

## How it is measured

One game cannot show how wrong a probability was. Many can. If a team keeps winning more than predicted, those misses share a cause: we have the team wrong. So we take pairs of a team's games within a half-season, multiply their misses, and average. Luck cancels out, and what remains is the variance of our error about teams. Pairs of starts by the same pitcher give the error about pitchers.

For the default model, on the log-odds scale:

| Source | Variance |
|---|---|
| Each team | 0.040 |
| Each named starter | 0.020 |
| Each unnamed starter | 0.022 |

A prediction adds up both teams and both starters. The range is the probability's log-odds plus or minus 1.28 standard deviations.

## Does it work?

The true probability of a game is never seen, so ranges cannot be checked one game at a time. Win totals can. Using only earlier seasons, we predicted a range for each team's wins through May and from June on, 690 totals from 2015 to 2026:

| 80% ranges for win totals | Held the real total |
|---|---|
| Treating probabilities as exact | 66% |
| Including our uncertainty | 80% |

## What it does not cover

- **One-game surprises.** The method finds errors that last across games. A star resting tonight is not in the range. If you know of one, say so separately.
- **Differences between teams.** Every team gets the same variance, so ranges are about equally wide in every game. We cannot yet say that one matchup is better understood than another.
- **Its own error.** The variances are estimates too, measured on the last 10 seasons.
