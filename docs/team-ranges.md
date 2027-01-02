# How often the team sports' ranges hold the truth

Measured on 2027-01-02, from the plan in PR 40. [How to read the uncertainty](uncertainty.md) explains ranges in general, and [the tennis study](tennis-ranges.md) asks the same about tennis.

**In short:** ranges do what they say, or close to it. On invented leagues, where we know every true chance, ranges hold it 76% to 82% of the time if our assumptions are right. **College ranges were off for clear favorites, and we fixed them.** When we gave a team over 80%, the range held the truth 69% of the time in college basketball and 62% in college football, and the favorite was usually *better* than the range said. Now it holds it 79% and 80% of the time. No probability changed.

## Two questions, answered separately

1. **If we knew the true chance, how often would the range hold it?** Only invented leagues can say, because nobody sees a true chance. They depend on what we assume when inventing them.
2. **On real games, is our error about teams the size we claim?** [Real games can say](uncertainty.md#how-we-check-the-ranges), on average. They cannot show whether any range holds the truth: a range half as wide as it should be gets the same mark (see "wrong on purpose" below).

## What to do about each model

We call a model right if its range holds the truth 75% to 85% of the time, and at least 70% in any group with over 5% of its games. We set these limits after the first runs, so treat them as a guide.

| Model | Invented leagues: holds the truth | Favorites above 80% | Real games: real error over claimed, practice / later | Advice |
|---|---|---|---|---|
| `cbb-roster-ratings` | 79%, was 76% | 79%, was 69% | 1.09 / 1.18 | **Corrected:** uses the normal curve |
| `cfb-team-ratings` | 80%, was 73% | 80%, was 62% | 1.07 / 0.98 | **Corrected:** uses the normal curve |
| `nba-team-ratings` | 76% | 69% | 1.17 / 1.86 | **Investigate:** too narrow since 2023 |
| `nfl-injury-ratings` | 79% | 74% | 0.91 / 0.78 | Keep |
| `nhl-team-ratings` | 82% | 72%, in 2% of games | 0.56 / 0.95 | Keep |
| `mlb-runs-starters` | 82% | none that clear | measured directly | Keep |
| `mlb-ensemble`, `mlb-team-elo` (deprecated) | 81% | none that clear | measured directly | Keep until they retire |
| `atp-player-ratings`, `wta-player-ratings` | 81%, 79% | 79%, 70% | [see tennis](tennis-ranges.md) | Done in the tennis study |

`mlb-home-rate` can also be called, and its range held 78%. The other baselines give no range. `cbb-team-ratings` and `nfl-team-ratings` use the same code as the primary models and run only in the live record, so they were not checked separately.

## The plan's main worry does not apply here

**Tennis ranges were too narrow because our own errors pulled down the fitted weight that turns points into log-odds. The team sports do not have this problem.** Their code uses the fitted weight too, so we compared it with the tennis fix, a slope worked out from the size of luck ("steep" in [the table](#other-ways-to-set-the-range)):

- It was no better in any league with normal luck, and 7 to 8 points worse with heavier tails.
- In hockey it would make ranges about a third too wide, because ratings learn from a blend of goals and shots whose luck is not the luck in who wins. The fitted weight handles that by itself.

The reason: ratings here are already pulled toward average by the right amount, and the probability divides by luck plus our doubt. Together these leave the weight almost untouched.

## The problem we did find: clear favorites

**Our ranges assumed the logistic curve, and college results follow the normal curve.** The two agree up to about 80%. Beyond that, the normal curve nears certainty sooner, so a strong favorite is safer than we say.

Real games show it. This compares the two curves, fitted on earlier seasons only. Gains are in thousandths of log loss, and above 0 the normal curve is better:

| League | Practice seasons | Later seasons |
|---|---|---|
| College basketball | **+0.31** (+0.14 to +0.49) | +0.46 (-0.11 to +0.80) |
| College football | **+0.43** (+0.07 to +0.78) | +0.31 (-0.40 to +0.75) |
| NBA | +0.00 (-0.08 to +0.09) | -0.08 (-0.28 to +0.09) |
| NFL | -0.03 (-0.36 to +0.22) | -0.01 (-0.31 to +0.28) |
| NHL | +0.01 (-0.01 to +0.03) | +0.04 (-0.00 to +0.09) |

| Favorites at 95% or more | Games | Won | We said | Normal curve |
|---|---|---|---|---|
| College basketball, 2010-2023 | 6,217 | 98.1% | 97.3% | 98.1% |
| College basketball, 2024-2026 | 1,417 | 98.3% | 97.5% | 98.3% |
| College football, 2010-2022 | 732 | 98.4% | 97.1% | 98.0% |
| College football, 2023-2025 | 126 | 98.4% | 96.9% | 97.9% |

**The fix:** college ranges now have their ends on the normal curve, around the points we expect (`range_around` in `nocap/engine/model.py`). The probability stays as it was. There was nothing to tune. On invented leagues:

| League | Range | Holds the truth | Favorites above 80% | Typical width |
|---|---|---|---|---|
| College basketball | before | 76% | 69% | 26 points |
| | now | 79% | 79% | 26 |
| College football | before | 73% | 62% | 38 |
| | now | 80% | 80% | 36 |

It also held up when we broke the assumptions: with heavier tails or logistic luck it held 79% to 81% in both. In the other leagues it changed the total by 2 points or less, and real games there do not favor the normal curve, so we left them alone.

**What is left:** the probability is still on the logistic curve. In 0.2% of invented college football games, all with favorites above 98%, it fell just outside the new range, so the range stretches to hold it. Using the normal curve for the probability too would be more consistent, and slightly more accurate. That needs a new model version and [a review](model-status.md).

## Invented leagues

`experiments/league_ranges.py` invents each league's teams, schedule, home edges, and results. The live code rates the teams, fits its weights on earlier seasons, and builds each range before seeing the result. We count the last four seasons of each history: three histories for college basketball and 12 for each other league. Brackets are the lowest and highest of any one history. Shared error is what the check on real games would report.

- **As claimed:** teams change just as the ratings assume, and luck is normal (in hockey, it comes from goals).
- **Sudden changes:** each team jumps once mid-season, by as much as a typical summer.
- **News we miss:** now and then a team is worse for a few weeks, and we do not know. The size is a guess.
- **Heavy tails:** more blowouts and shocks than normal luck gives (Student's t, 5 degrees of freedom).

| League | Invented world | Range holds the true chance | Favorite truly worse | Truly better | Points wide | Shared error, margins / wins | Fitted weight |
|---|---|---|---|---|---|---|---|
| College basketball | as claimed | 79% (78% to 79%) | 10% | 11% | 26 | 0.96 / 0.96 | 1.66 |
| College basketball | *wrong on purpose:* half as wide | 47% (46% to 48%) | 26% | 27% | 13 | 0.96 / 0.96 | |
| College basketball | 50% more real variance | 76% (75% to 76%) | 11% | 13% | 26 | 1.25 / 1.12 | 1.71 |
| College basketball | half the real variance | 82% (81% to 83%) | 9% | 9% | 25 | 0.68 / 0.80 | 1.56 |
| College basketball | sudden changes | 68% (67% to 69%) | 15% | 16% | 25 | 1.45 / 1.34 | 1.73 |
| College basketball | news we miss | 72% (71% to 73%) | 13% | 15% | 25 | 1.08 / 1.06 | 1.64 |
| College basketball | heavy tails | 79% (79% to 79%) | 11% | 10% | 28 | 0.96 / 1.00 | 1.88 |
| College basketball | logistic luck | 80% (80% to 80%) | 11% | 9% | 27 | 0.98 / 1.00 | 1.79 |
| College basketball | one home advantage for all | 80% (79% to 80%) | 10% | 10% | 26 | 0.96 / 0.94 | 1.66 |
| College basketball | conferences rarely meet | 78% (77% to 78%) | 10% | 12% | 25 | 0.99 / 1.03 | 1.62 |
| College basketball | *wrong on purpose:* claims a quarter of the variance | 62% (61% to 63%) | 17% | 21% | 21 | 2.65 / 1.94 | 1.82 |
| College football | as claimed | 80% (76% to 83%) | 10% | 10% | 36 | 1.01 / 0.98 | 1.68 |
| College football | *wrong on purpose:* half as wide | 49% (46% to 52%) | 25% | 26% | 19 | 1.01 / 0.98 | |
| College football | 50% more real variance | 76% (72% to 80%) | 11% | 13% | 35 | 1.36 / 1.17 | 1.71 |
| College football | half the real variance | 85% (82% to 87%) | 8% | 7% | 37 | 0.67 / 0.80 | 1.59 |
| College football | sudden changes | 70% (67% to 74%) | 13% | 17% | 35 | 1.29 / 1.18 | 1.70 |
| College football | news we miss | 77% (73% to 80%) | 11% | 12% | 36 | 1.07 / 1.06 | 1.66 |
| College football | heavy tails | 81% (77% to 82%) | 11% | 8% | 38 | 1.00 / 0.98 | 1.83 |
| College football | logistic luck | 82% (79% to 84%) | 10% | 8% | 38 | 0.99 / 0.99 | 1.77 |
| College football | conferences rarely meet | 80% (76% to 83%) | 10% | 10% | 38 | 1.03 / 0.99 | 1.68 |
| College football | no extra doubt in bowls | 81% (77% to 84%) | 9% | 10% | 37 | 1.01 / 0.97 | 1.68 |
| College football | *wrong on purpose:* claims a quarter of the variance | 61% (57% to 65%) | 16% | 23% | 29 | 3.15 / 1.85 | 1.83 |
| NBA | as claimed | 76% (71% to 78%) | 11% | 13% | 22 | 0.95 / 1.01 | 1.62 |
| NBA | *wrong on purpose:* half as wide | 45% (41% to 48%) | 26% | 29% | 11 | 0.95 / 1.01 | |
| NBA | 50% more real variance | 73% (68% to 77%) | 12% | 15% | 23 | 1.22 / 1.16 | 1.70 |
| NBA | half the real variance | 78% (74% to 82%) | 11% | 11% | 21 | 0.69 / 0.89 | 1.47 |
| NBA | sudden changes | 72% (68% to 76%) | 12% | 15% | 23 | 1.30 / 1.19 | 1.70 |
| NBA | news we miss | 66% (62% to 70%) | 15% | 19% | 22 | 1.30 / 1.35 | 1.60 |
| NBA | heavy tails | 75% (68% to 77%) | 11% | 14% | 25 | 1.04 / 1.12 | 1.86 |
| NBA | logistic luck | 75% (71% to 77%) | 11% | 15% | 24 | 0.92 / 0.89 | 1.75 |
| NBA | one home advantage for all | 78% (72% to 80%) | 10% | 12% | 22 | 0.95 / 1.08 | 1.60 |
| NBA | *wrong on purpose:* claims a quarter of the variance | 62% (57% to 66%) | 18% | 20% | 18 | 2.51 / 1.74 | 1.90 |
| NFL | as claimed | 79% (74% to 84%) | 9% | 13% | 32 | 1.03 / 1.05 | 1.62 |
| NFL | *wrong on purpose:* half as wide | 47% (42% to 51%) | 24% | 30% | 16 | 1.03 / 1.05 | |
| NFL | 50% more real variance | 75% (70% to 80%) | 10% | 15% | 34 | 1.39 / 1.21 | 1.75 |
| NFL | half the real variance | 84% (79% to 88%) | 7% | 9% | 29 | 0.67 / 0.94 | 1.43 |
| NFL | sudden changes | 75% (71% to 80%) | 10% | 14% | 34 | 1.23 / 1.07 | 1.78 |
| NFL | news we miss | 73% (68% to 79%) | 11% | 15% | 32 | 1.15 / 1.08 | 1.61 |
| NFL | heavy tails | 77% (73% to 81%) | 10% | 13% | 37 | 0.99 / 1.05 | 1.87 |
| NFL | logistic luck | 76% (69% to 82%) | 10% | 14% | 34 | 1.01 / 1.04 | 1.74 |
| NFL | *wrong on purpose:* claims a quarter of the variance | 57% (53% to 61%) | 19% | 23% | 23 | 3.56 / 2.38 | 1.90 |
| NHL | as claimed | 82% (78% to 85%) | 9% | 9% | 13 | 0.93 / 0.90 | 1.21 |
| NHL | *wrong on purpose:* half as wide | 49% (46% to 53%) | 25% | 25% | 7 | 0.93 / 0.90 | |
| NHL | 50% more real variance | 77% (74% to 81%) | 11% | 12% | 13 | 1.13 / 1.03 | 1.26 |
| NHL | half the real variance | 88% (81% to 92%) | 6% | 6% | 13 | 0.63 / 0.61 | 1.17 |
| NHL | sudden changes | 80% (74% to 85%) | 9% | 10% | 13 | 0.86 / 0.76 | 1.22 |
| NHL | news we miss | 62% (59% to 64%) | 18% | 19% | 13 | 1.84 / 1.86 | 1.22 |
| NHL | *wrong on purpose:* claims a quarter of the variance | 62% (57% to 66%) | 19% | 19% | 10 | 2.83 / 2.08 | 1.32 |

**What stands out:**

- **Missed news and sudden changes cost the most,** up to 20 points of coverage. Our ranges leave these out, and say so.
- **The real-games check catches ratings that are too sure of themselves** ("claims a quarter of the variance": 2.5 to 3.6), but not a range that is too thin for another reason ("half as wide": about 1).
- **Doubt about each team's own home advantage is left out of the range.** It costs about 2 points of coverage in the NBA, and 1 in college basketball.

### Which games

| League | Games, as claimed | Share of games | Range holds the true chance | Favorite truly worse | Truly better | Points wide |
|---|---|---|---|---|---|---|
| College basketball | first 4 weeks | 23.5% | 79% (79% to 80%) | 10% | 11% | 35 |
| College basketball | later | 76.5% | 78% (77% to 79%) | 10% | 11% | 25 |
| College basketball | surest third | 33.3% | 78% (77% to 79%) | 11% | 11% | 23 |
| College basketball | least sure third | 33.3% | 79% (79% to 80%) | 10% | 11% | 33 |
| College basketball | favorite at 50% to 60% | 25.0% | 79% (77% to 79%) | 11% | 11% | 30 |
| College basketball | favorite at 60% to 80% | 47.0% | 79% (77% to 79%) | 10% | 11% | 26 |
| College basketball | favorite above 80% | 28.0% | 79% (78% to 80%) | 10% | 11% | 16 |
| College basketball | favorite above 90% | 8.9% | 79% (78% to 80%) | 10% | 11% | 9 |
| College basketball | same conference | 61.4% | 78% (77% to 79%) | 11% | 11% | 24 |
| College basketball | two conferences | 38.6% | 79% (79% to 80%) | 10% | 11% | 31 |
| College basketball | neutral site, regular season | 7.2% | 78% (78% to 79%) | 10% | 11% | 33 |
| College football | first 4 weeks | 29.4% | 80% (76% to 83%) | 10% | 11% | 38 |
| College football | later | 70.6% | 80% (77% to 83%) | 10% | 10% | 36 |
| College football | surest third | 33.3% | 80% (77% to 85%) | 10% | 10% | 34 |
| College football | least sure third | 33.3% | 80% (76% to 83%) | 10% | 11% | 38 |
| College football | favorite at 50% to 60% | 20.8% | 79% (75% to 83%) | 10% | 11% | 45 |
| College football | favorite at 60% to 80% | 41.0% | 80% (76% to 83%) | 10% | 10% | 39 |
| College football | favorite above 80% | 38.1% | 80% (76% to 84%) | 9% | 10% | 19 |
| College football | favorite above 90% | 18.2% | 81% (76% to 84%) | 9% | 10% | 9 |
| College football | same conference | 63.9% | 80% (77% to 83%) | 10% | 10% | 37 |
| College football | two conferences | 31.6% | 80% (75% to 84%) | 10% | 11% | 33 |
| College football | bowls | 4.5% | 81% (74% to 88%) | 9% | 10% | 38 |
| NBA | first 4 weeks | 17.0% | 76% (71% to 82%) | 10% | 13% | 27 |
| NBA | later | 83.0% | 75% (71% to 78%) | 11% | 13% | 22 |
| NBA | surest third | 33.3% | 75% (72% to 79%) | 11% | 14% | 21 |
| NBA | least sure third | 33.3% | 76% (71% to 81%) | 11% | 13% | 25 |
| NBA | favorite at 50% to 60% | 37.7% | 77% (72% to 80%) | 11% | 12% | 24 |
| NBA | favorite at 60% to 80% | 52.9% | 76% (71% to 79%) | 11% | 13% | 21 |
| NBA | favorite above 80% | 9.4% | 69% (65% to 74%) | 11% | 20% | 13 |
| NBA | favorite above 90% | 0.9% | 61% (49% to 74%) | 12% | 26% | 8 |
| NFL | first 4 weeks | 23.9% | 78% (73% to 85%) | 10% | 12% | 34 |
| NFL | later | 76.1% | 79% (73% to 85%) | 8% | 13% | 31 |
| NFL | surest third | 33.4% | 79% (74% to 85%) | 8% | 13% | 31 |
| NFL | least sure third | 33.3% | 78% (75% to 82%) | 10% | 13% | 34 |
| NFL | favorite at 50% to 60% | 45.7% | 79% (74% to 83%) | 10% | 11% | 34 |
| NFL | favorite at 60% to 80% | 50.2% | 78% (74% to 85%) | 8% | 14% | 30 |
| NFL | favorite above 80% | 4.2% | 74% (62% to 86%) | 7% | 19% | 20 |
| NHL | first 4 weeks | 16.0% | 82% (76% to 86%) | 9% | 9% | 13 |
| NHL | later | 84.0% | 82% (78% to 85%) | 9% | 9% | 13 |
| NHL | surest third | 33.3% | 82% (78% to 87%) | 9% | 9% | 13 |
| NHL | least sure third | 33.3% | 82% (78% to 86%) | 9% | 9% | 13 |
| NHL | favorite at 50% to 60% | 50.6% | 83% (79% to 86%) | 8% | 8% | 14 |
| NHL | favorite at 60% to 80% | 47.6% | 81% (77% to 85%) | 9% | 10% | 12 |
| NHL | favorite above 80% | 1.9% | 72% (53% to 90%) | 8% | 19% | 8 |

College football's first four weeks and games between conferences have the most lopsided games. Before the fix they held the truth 67% and 66% of the time.

### Other ways to set the range

"Logistic" is what the NBA, NFL, and NHL use, and what college sports used before. "Normal curve" is what college sports use now. "Steep" is the tennis fix. "Centered" puts the range around the points we expect, still on the logistic curve. The last four columns are for favorites above 80%.

| League | Invented world | Range | Range holds the true chance | Favorite truly worse | Truly better | Points wide | Above 80%: holds | worse | better | wide |
|---|---|---|---|---|---|---|---|---|---|---|
| College basketball | as claimed | logistic | 76% (75% to 78%) | 9% | 15% | 26 | 69% (68% to 71%) | 7% | 24% | 16 |
| College basketball | as claimed | steep | 75% (73% to 77%) | 10% | 16% | 25 | 67% (65% to 70%) | 8% | 25% | 15 |
| College basketball | as claimed | centered | 77% (76% to 78%) | 10% | 13% | 26 | 70% (70% to 72%) | 10% | 19% | 14 |
| College basketball | as claimed | normal curve | 79% (78% to 79%) | 10% | 11% | 26 | 79% (78% to 80%) | 10% | 11% | 16 |
| College basketball | 50% more real variance | logistic | 72% (71% to 74%) | 10% | 18% | 26 | 64% (63% to 67%) | 8% | 28% | 15 |
| College basketball | 50% more real variance | steep | 69% (68% to 72%) | 11% | 20% | 25 | 61% (60% to 64%) | 9% | 30% | 14 |
| College basketball | 50% more real variance | centered | 73% (72% to 74%) | 11% | 16% | 26 | 66% (65% to 68%) | 11% | 24% | 14 |
| College basketball | 50% more real variance | normal curve | 76% (75% to 76%) | 11% | 13% | 26 | 76% (75% to 77%) | 11% | 13% | 15 |
| College basketball | heavy tails | logistic | 78% (78% to 79%) | 9% | 13% | 29 | 80% (79% to 81%) | 7% | 13% | 17 |
| College basketball | heavy tails | steep | 70% (70% to 71%) | 12% | 17% | 24 | 72% (71% to 73%) | 10% | 18% | 14 |
| College basketball | heavy tails | centered | 79% (78% to 79%) | 11% | 11% | 28 | 81% (80% to 81%) | 10% | 9% | 15 |
| College basketball | heavy tails | normal curve | 79% (79% to 79%) | 11% | 10% | 28 | 84% (83% to 85%) | 12% | 5% | 17 |
| College basketball | logistic luck | logistic | 79% (78% to 79%) | 9% | 13% | 28 | 78% (77% to 78%) | 8% | 14% | 16 |
| College basketball | logistic luck | steep | 73% (73% to 74%) | 11% | 16% | 25 | 73% (72% to 74%) | 10% | 18% | 14 |
| College basketball | logistic luck | centered | 79% (79% to 79%) | 10% | 11% | 27 | 79% (79% to 80%) | 10% | 11% | 15 |
| College basketball | logistic luck | normal curve | 80% (80% to 80%) | 11% | 9% | 27 | 84% (83% to 84%) | 11% | 5% | 16 |
| College football | as claimed | logistic | 73% (70% to 77%) | 7% | 20% | 38 | 62% (58% to 71%) | 5% | 33% | 21 |
| College football | as claimed | steep | 71% (68% to 74%) | 8% | 21% | 36 | 60% (56% to 68%) | 6% | 34% | 20 |
| College football | as claimed | centered | 74% (72% to 77%) | 9% | 16% | 36 | 65% (60% to 73%) | 9% | 26% | 18 |
| College football | as claimed | normal curve | 80% (76% to 83%) | 10% | 10% | 36 | 80% (76% to 84%) | 10% | 10% | 19 |
| College football | 50% more real variance | logistic | 67% (64% to 71%) | 8% | 25% | 36 | 57% (53% to 64%) | 6% | 38% | 20 |
| College football | 50% more real variance | steep | 64% (60% to 67%) | 9% | 27% | 34 | 54% (50% to 61%) | 7% | 39% | 18 |
| College football | 50% more real variance | centered | 68% (66% to 71%) | 11% | 21% | 34 | 59% (56% to 65%) | 10% | 31% | 16 |
| College football | 50% more real variance | normal curve | 75% (72% to 79%) | 11% | 13% | 35 | 75% (72% to 79%) | 11% | 14% | 18 |
| College football | heavy tails | logistic | 78% (73% to 82%) | 8% | 14% | 40 | 79% (73% to 84%) | 5% | 16% | 22 |
| College football | heavy tails | steep | 71% (67% to 74%) | 10% | 19% | 35 | 72% (67% to 76%) | 7% | 20% | 19 |
| College football | heavy tails | centered | 79% (75% to 81%) | 10% | 11% | 38 | 81% (76% to 84%) | 10% | 9% | 18 |
| College football | heavy tails | normal curve | 80% (77% to 81%) | 12% | 8% | 38 | 82% (75% to 87%) | 15% | 3% | 20 |
| College football | logistic luck | logistic | 77% (75% to 80%) | 7% | 16% | 39 | 74% (70% to 77%) | 5% | 20% | 22 |
| College football | logistic luck | steep | 72% (70% to 75%) | 9% | 19% | 35 | 70% (66% to 73%) | 7% | 24% | 19 |
| College football | logistic luck | centered | 79% (76% to 81%) | 10% | 11% | 37 | 79% (75% to 81%) | 9% | 12% | 18 |
| College football | logistic luck | normal curve | 81% (78% to 83%) | 11% | 8% | 38 | 83% (78% to 87%) | 13% | 4% | 19 |
| NBA | as claimed | logistic | 76% (71% to 78%) | 11% | 13% | 22 | 69% (65% to 74%) | 11% | 20% | 13 |
| NBA | as claimed | steep | 75% (72% to 78%) | 11% | 14% | 22 | 68% (64% to 76%) | 12% | 20% | 13 |
| NBA | as claimed | centered | 76% (71% to 78%) | 12% | 12% | 22 | 69% (65% to 74%) | 13% | 17% | 13 |
| NBA | as claimed | normal curve | 75% (70% to 78%) | 12% | 13% | 21 | 74% (71% to 78%) | 12% | 13% | 14 |
| NBA | 50% more real variance | logistic | 73% (68% to 77%) | 12% | 15% | 23 | 67% (60% to 71%) | 11% | 22% | 13 |
| NBA | 50% more real variance | steep | 70% (67% to 74%) | 13% | 17% | 21 | 63% (59% to 68%) | 13% | 24% | 12 |
| NBA | 50% more real variance | centered | 73% (69% to 77%) | 13% | 14% | 22 | 67% (62% to 71%) | 13% | 20% | 13 |
| NBA | 50% more real variance | normal curve | 73% (69% to 76%) | 13% | 14% | 22 | 73% (68% to 76%) | 13% | 15% | 14 |
| NBA | heavy tails | logistic | 75% (68% to 77%) | 11% | 14% | 25 | 76% (63% to 82%) | 10% | 15% | 15 |
| NBA | heavy tails | steep | 67% (64% to 71%) | 15% | 18% | 22 | 68% (59% to 75%) | 13% | 19% | 13 |
| NBA | heavy tails | centered | 75% (68% to 77%) | 12% | 13% | 25 | 76% (64% to 82%) | 12% | 12% | 14 |
| NBA | heavy tails | normal curve | 74% (68% to 77%) | 12% | 14% | 24 | 80% (70% to 85%) | 11% | 9% | 15 |
| NBA | logistic luck | logistic | 75% (71% to 77%) | 11% | 15% | 24 | 74% (66% to 79%) | 9% | 17% | 14 |
| NBA | logistic luck | steep | 70% (65% to 75%) | 13% | 17% | 22 | 70% (63% to 75%) | 11% | 20% | 13 |
| NBA | logistic luck | centered | 75% (71% to 77%) | 11% | 14% | 23 | 75% (68% to 79%) | 11% | 15% | 14 |
| NBA | logistic luck | normal curve | 74% (70% to 76%) | 11% | 15% | 23 | 79% (73% to 85%) | 10% | 11% | 15 |
| NFL | as claimed | logistic | 79% (74% to 84%) | 9% | 13% | 32 | 74% (62% to 86%) | 7% | 19% | 20 |
| NFL | as claimed | steep | 78% (74% to 83%) | 9% | 13% | 32 | 73% (62% to 85%) | 7% | 20% | 20 |
| NFL | as claimed | centered | 79% (74% to 84%) | 10% | 12% | 32 | 75% (62% to 89%) | 10% | 15% | 19 |
| NFL | as claimed | normal curve | 78% (73% to 83%) | 10% | 12% | 31 | 79% (62% to 92%) | 9% | 12% | 21 |
| NFL | 50% more real variance | logistic | 75% (70% to 80%) | 10% | 15% | 34 | 71% (63% to 82%) | 8% | 22% | 21 |
| NFL | 50% more real variance | steep | 71% (67% to 76%) | 12% | 17% | 32 | 65% (57% to 73%) | 10% | 26% | 19 |
| NFL | 50% more real variance | centered | 75% (69% to 80%) | 11% | 14% | 34 | 72% (59% to 83%) | 10% | 18% | 20 |
| NFL | 50% more real variance | normal curve | 75% (69% to 80%) | 11% | 14% | 33 | 76% (63% to 85%) | 10% | 15% | 22 |
| NFL | heavy tails | logistic | 77% (73% to 81%) | 10% | 13% | 37 | 78% (72% to 83%) | 9% | 13% | 23 |
| NFL | heavy tails | steep | 69% (65% to 73%) | 13% | 18% | 32 | 70% (62% to 78%) | 12% | 18% | 19 |
| NFL | heavy tails | centered | 78% (74% to 81%) | 10% | 12% | 36 | 79% (72% to 86%) | 11% | 10% | 22 |
| NFL | heavy tails | normal curve | 77% (72% to 81%) | 11% | 12% | 35 | 83% (76% to 91%) | 11% | 6% | 23 |
| NFL | logistic luck | logistic | 76% (69% to 82%) | 10% | 14% | 34 | 75% (67% to 91%) | 9% | 16% | 22 |
| NFL | logistic luck | steep | 72% (66% to 76%) | 12% | 16% | 32 | 70% (56% to 91%) | 11% | 19% | 20 |
| NFL | logistic luck | centered | 77% (69% to 83%) | 11% | 12% | 34 | 77% (70% to 86%) | 12% | 12% | 20 |
| NFL | logistic luck | normal curve | 76% (69% to 83%) | 12% | 13% | 33 | 81% (73% to 86%) | 11% | 8% | 22 |
| NHL | as claimed | logistic | 82% (78% to 85%) | 9% | 9% | 13 | 72% (53% to 90%) | 8% | 19% | 8 |
| NHL | as claimed | steep | 92% (90% to 95%) | 4% | 4% | 17 | 83% (71% to 100%) | 4% | 12% | 11 |
| NHL | as claimed | centered | 82% (78% to 85%) | 9% | 9% | 13 | 73% (58% to 90%) | 10% | 17% | 8 |
| NHL | as claimed | normal curve | 80% (77% to 83%) | 9% | 11% | 13 | 76% (61% to 90%) | 8% | 16% | 9 |
| NHL | 50% more real variance | logistic | 77% (74% to 81%) | 11% | 12% | 13 | 68% (47% to 79%) | 13% | 19% | 8 |
| NHL | 50% more real variance | steep | 87% (85% to 89%) | 6% | 7% | 17 | 77% (61% to 89%) | 9% | 14% | 10 |
| NHL | 50% more real variance | centered | 77% (74% to 81%) | 12% | 11% | 13 | 67% (46% to 77%) | 16% | 17% | 8 |
| NHL | 50% more real variance | normal curve | 76% (72% to 80%) | 11% | 13% | 13 | 72% (49% to 81%) | 13% | 15% | 9 |

## Baseball

`experiments/mlb_ranges.py` invents 17 seasons of series, doubleheaders, rotations, and box scores. The live code rates teams and starters, measures its own error as `scripts/backtest.py` does, and builds each range. We chose the sizes so that the measured errors come out near those on our real card. Ten histories for each row.

| Invented world | Range holds the true chance | Favorite truly worse | Truly better | Points wide | Real error over claimed |
|---|---|---|---|---|---|
| as real as we could make it | 82% (77% to 88%) | 9% | 9% | 18 | 0.93 |
| no change at the end of July | 83% (78% to 91%) | 9% | 8% | 17 | 0.87 |
| twice the change at the end of July | 83% (74% to 87%) | 9% | 9% | 20 | 0.89 |
| teams drift twice as fast | 84% (78% to 91%) | 8% | 8% | 23 | 0.85 |
| pitchers change within a season | 82% (78% to 86%) | 9% | 9% | 20 | 0.92 |
| pitchers further apart | 82% (76% to 88%) | 9% | 9% | 20 | 0.93 |
| one starter in ten is replaced late | 82% (75% to 90%) | 9% | 10% | 19 | 0.94 |
| news we miss | 79% (71% to 83%) | 10% | 11% | 20 | 1.08 |

| Model | Case, in the first world | Range holds the true chance | Favorite truly worse | Truly better | Points wide |
|---|---|---|---|---|---|
| mlb-home-rate | no starters used | 78% (73% to 87%) | 10% | 11% | 26 |
| mlb-home-rate | two named, ratings held for a month | 78% (73% to 87%) | 10% | 11% | 26 |
| mlb-team-elo | no starters used | 81% (75% to 89%) | 9% | 10% | 18 |
| mlb-team-elo | two named, ratings held for a month | 79% (73% to 87%) | 10% | 11% | 18 |
| mlb-runs-starters | two named | 82% (77% to 88%) | 9% | 9% | 18 |
| mlb-runs-starters | one named | 81% (76% to 88%) | 9% | 9% | 18 |
| mlb-runs-starters | none named | 81% (76% to 89%) | 9% | 9% | 19 |
| mlb-runs-starters | two named, ratings held for a month | 80% (75% to 87%) | 11% | 10% | 18 |
| mlb-ensemble | two named | 81% (75% to 89%) | 9% | 10% | 18 |
| mlb-ensemble | one named | 81% (75% to 89%) | 9% | 10% | 18 |
| mlb-ensemble | none named | 81% (76% to 89%) | 9% | 10% | 18 |
| mlb-ensemble | two named, ratings held for a month | 79% (73% to 87%) | 10% | 11% | 18 |
| mlb-runs-starters | April | 77% (66% to 83%) | 15% | 8% | 17 |
| mlb-runs-starters | May and June | 82% (74% to 88%) | 10% | 9% | 17 |
| mlb-runs-starters | July | 85% (81% to 92%) | 7% | 8% | 17 |
| mlb-runs-starters | August | 81% (67% to 88%) | 8% | 11% | 20 |
| mlb-runs-starters | September | 84% (73% to 92%) | 6% | 10% | 20 |
| mlb-runs-starters | favorite at 50% to 60% | 82% (76% to 89%) | 9% | 9% | 18 |
| mlb-runs-starters | favorite above 60% | 80% (74% to 87%) | 10% | 10% | 17 |

Measured variances in the first world, on the log-odds scale:

| Model | Team through July | From August | Named starter | Unnamed starter |
|---|---|---|---|---|
| mlb-home-rate | 0.073 | 0.099 | 0.012 | 0.012 |
| mlb-team-elo | 0.031 | 0.042 | 0.012 | 0.012 |
| mlb-runs-starters | 0.031 | 0.042 | 0.010 | 0.013 |
| mlb-ensemble | 0.030 | 0.040 | 0.011 | 0.013 |

- **Measuring with ratings held for a month makes live ranges only slightly wide:** they hold about 2 points more than the month-old ratings do.
- **The method varies from history to history** (77% to 88%), because ten seasons are not many for measuring such small errors.
- **April is the weakest month.** Ranges do not widen for new rosters.
- **The step on August 1 is sudden.** Ranges hold the truth on both sides of it, even if trades matter twice as much, or not at all.

## Real games

The full tables come from `python scripts/ranges.py <league>`, which now also tries other windows, leaves out each season in turn, and compares the two curves. Real error over claimed, by margins:

| League | Seasons | Games | Result | Windows of 7 to 56 days | Leaving out one season | By wins |
|---|---|---|---|---|---|---|
| College basketball | 2010-2023 | 74,648 | 1.09 (1.03 to 1.14) | 1.02 to 1.12 | 1.07 to 1.10 | 1.05 |
| | 2024-2026 | 17,239 | 1.18 (1.12 to 1.28) | 1.14 to 1.18 | 1.13 to 1.21 | 1.05 |
| College football | 2010-2022 | 9,576 | 1.07 (0.97 to 1.17) | 0.95 to 1.07 | 1.05 to 1.10 | 0.93 |
| | 2023-2025 | 2,395 | 0.98 (0.81 to 1.27) | 0.90 to 0.98 | 0.85 to 1.07 | 1.21 |
| NBA | 2008-2022 | 19,134 | 1.17 (1.02 to 1.32) | 1.07 to 1.17 | 1.14 to 1.22 | 0.95 |
| | 2023-2026 | 5,278 | 1.86 (1.38 to 2.34) | 1.64 to 1.86 | 1.64 to 2.11 | 1.33 |
| NFL | 2010-2021 | 3,202 | 0.91 (0.72 to 1.09) | 0.76 to 1.00 | 0.86 to 0.98 | 1.04 |
| | 2022-2026 | 1,370 | 0.78 (0.45 to 1.07) | 0.44 to 1.03 | 0.68 to 0.91 | 1.36 |
| NHL | 2014-2022 | 11,534 | 0.56 (0.44 to 0.69) | 0.47 to 0.76 | 0.52 to 0.60 | 0.56 |
| | 2023-2026 | 5,581 | 0.95 (0.68 to 1.18) | 0.94 to 1.03 | 0.84 to 1.07 | 0.46 |

- **NBA ranges have been too narrow since 2023,** whichever season or window we use. Luck in final margins grew too, which makes up for part of it: ranges may need to be about a fifth wider. This test has no injuries, and the live model does, so the live record should settle it.
- **The NHL's two periods still disagree.** Later seasons say right on margins. Wins are too noisy to say.
- **The pairs are sound.** Both games are in the same season, ratings are frozen before the first, and a rematch is one pair. Later seasons were looked at before, so they are not a clean test.
- **Baseball:** `python scripts/backtest.py --check` still matches what we publish. Ranges held 81% of 2,070 monthly win totals.

## Run it again

| Check | Command | Data |
|---|---|---|
| Invented leagues | `python experiments/league_ranges.py`, or with a league's name | None |
| Invented baseball | `python experiments/mlb_ranges.py` | None |
| Real games, NFL | `python scripts/ranges.py nfl` | Open |
| Real games, other leagues | The "League test" workflow, with `ranges` | Private archive |
| Real baseball | `python scripts/backtest.py --check` | Open |
| Quick version, in our tests | `pytest tests/test_league_ranges.py` | None |

Histories are numbered from 0, and each number always gives the same one. On four cores, the first takes about six minutes and the second two. We used Python 3.13.

## What this does not show

- **Invented leagues are simpler than real ones.** Teams are less spread out in our NFL than in the real one, schedules are random, and NFL ties, playoffs, and goalies are left out.
- **College basketball weights are fitted on five invented seasons,** not ten, to save time.
- **Differences of 2 or 3 points are within the noise** for the NFL, NBA, NHL, and baseball, where histories differ by 8 to 13 points.

## For a new model with a range

1. Say what the range covers, and what it leaves out.
2. Invent a league by the model's own assumptions, and check that the range holds the truth 75% to 85% of the time.
3. Look at clear favorites separately. Most faults show there first.
4. Break the assumptions one at a time, and include a range that is wrong on purpose.
5. On real games, measure shared error (`scripts/ranges.py`) on practice seasons.
6. Check that the served range is the tested one, from the published, rounded ratings.
7. Never set a range by closing odds.
