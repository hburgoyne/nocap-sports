# Tennis experiments

Every idea we tried for the tennis models, including the ones that failed. Read this before you test an idea, and add yours when you are done, whatever it found.

**Last run:** 2027-01-02, on `atp-player-ratings` and `wta-player-ratings` 0.1.0.

## How we test an idea

Each tour has its own ratings and settings. We predict each season in turn, with weights fitted on the five seasons before it, and score only completed main-draw matches.

- **Practice:** 2011-2022, 29,235 men's matches and 29,052 women's. The code never loads later ones while you develop.
- **Final check:** 2023-2026, 10,376 and 15,244 matches, scored once for the finished settings. They are now used up. The live record is the next clean test.

Results start in 2007, so that ratings have settled by 2011. Qualifying matches start in 2022 and teach the ratings, but are scored apart.

```bash
python experiments/tennis.py atp surface     # rerun any idea whose name starts with "surface", or wta
```

This needs an [AcesAPI](https://acesapi.com) or [SportsDataHQ](https://sportsdatahq.com) key. A full history costs about 540 credits, more than AcesAPI's free month, so use SportsDataHQ for it. Maintainers can run the "League test" workflow on our private archive.

## How the model works

Each player has an overall level and a difference on hard courts, clay, and grass. The model keeps how sure it is of all four, and every result moves the less certain ones more. It learns from the share of games won, mixed with who won, not from wins alone. Nothing favors the player listed first, so swapping them swaps the answer.

## The final check

| Matches, 2023-2026 | 50% each | Our model | Winners picked |
|---|---|---|---|
| Men (10,376) | 0.6931 | **0.6090** | 66.2% |
| of those, best of five (1,947) | 0.6931 | 0.5430 | 72.7% |
| of those, on hard courts (6,003) | 0.6931 | 0.6061 | 66.5% |
| of those, on clay (3,161) | 0.6931 | 0.6184 | 65.2% |
| of those, on grass (1,212) | 0.6931 | 0.5987 | 67.9% |
| Women (15,244) | 0.6931 | **0.6066** | 66.3% |
| of those, on hard courts (7,939) | 0.6931 | 0.6073 | 66.4% |
| of those, on clay (5,423) | 0.6931 | 0.6036 | 66.3% |
| of those, on grass (1,411) | 0.6931 | 0.6087 | 66.5% |

**The probabilities hold up.** Favorites given 60% to 70% won 65.0% of the men's matches (we said 64.9%) and 64.0% of the women's (64.8%). Those given 80% to 90% won 85.7% (84.3%) and 86.3% (84.2%).

**Men's qualifying is harder:** 0.6519 over 6,269 matches since 2022. Many of those players come from Challenger events, which we do not see. Women's qualifying scored 0.6180 over 8,087.

**Players we barely know are not the weak spot.** Matches where one player had fewer than 10 earlier ones scored well (0.5592 and 0.5644), because most of them lose to established players. Newcomers start below the average for that reason.

**What we leave out:** of the main-draw matches from 2011 to 2026, 3.0% of the men's and 3.1% of the women's ended in a retirement or default, 0.6% and 0.7% in a walkover, and 0.2% have no recorded end.

## How the settings were chosen

We searched one setting at a time on the practice seasons, about 90 values for the men and 60 for the women, and rounded the best. Near the best values the score hardly moves.

## Every idea, against the current model

*Gain* is how much lower log loss got on 2011-2022, in thousandths, with a 95% interval. For scale, the whole model gains about 84 over a coin flip for the men on the final check, and 87 for the women. A row for something we kept shows what happens when it is **removed** or replaced, so its gain is negative. "Null" means the interval includes zero.

| Name | Idea | Men | Women | Result |
|---|---|---|---|---|
| `elo-overall` | Plain Elo from wins, no surfaces | -10.25 (-12.14 to -8.44) | -9.09 (-10.78 to -7.40) | Much worse |
| `elo-blend` | Plain Elo, half overall and half on this surface | -5.93 (-7.64 to -4.25) | -8.58 (-10.32 to -6.73) | Much worse |
| `surface-none` | Ignore the surface | -5.88 (-7.24 to -4.59) | -2.23 (-3.01 to -1.44) | **Kept surfaces** |
| `surface-half` | Half as much room for surface differences | -0.49 (-0.82 to -0.18) | -0.34 (-0.63 to -0.06) | Worse |
| `surface-double` | Twice as much | -0.32 (-0.67 to +0.05) | -0.29 (-0.64 to +0.05) | Null |
| `learn-games-only` | Learn from games won, not who won | -0.98 (-1.49 to -0.53) | -0.39 (-0.75 to -0.01) | Worse |
| `learn-mostly-wins` | Learn almost only from who won | -3.38 (-4.36 to -2.31) | -4.14 (-5.21 to -3.08) | Worse. **Games carry most of the information** |
| `drift-half` | Players change half as fast | -0.51 (-0.96 to -0.05) | -0.76 (-1.29 to -0.21) | Worse |
| `drift-double` | Twice as fast | -0.50 (-0.86 to -0.13) | -0.88 (-1.40 to -0.37) | Worse |
| `newcomer-average` | Newcomers start at 0 | -0.00 (-0.00 to +0.00) | +0.00 (-0.00 to +0.00) | Null |
| `five-same` | Treat best of five like best of three | -1.69 (-2.32 to -1.07) | | **Kept the difference** |
| `layoff` | No match for over 60 days | +0.46 (+0.09 to +0.83) | +0.22 (-0.09 to +0.55) | Small gain. Left out for now |
| `layoff-and-meetings` | `layoff` and `head-to-head` together | +1.03 (+0.50 to +1.56) | +0.61 (+0.02 to +1.20) | **Best lead.** [Being compared on live matches](../docs/tennis-challenger.md) |
| `change-on-surfaces-slow` | Surface differences change as slowly as the men's | | -0.04 (-0.11 to +0.03) | Null |
| `change-on-surfaces-fast` | As fast as the women's | -0.19 (-0.46 to +0.08) | | Null |
| `tired` | Games played in the last three days | -0.01 (-0.19 to +0.16) | -0.03 (-0.13 to +0.06) | Null |
| `head-to-head` | Past meetings, beyond what the ratings learned | +0.54 (+0.18 to +0.91) | +0.37 (-0.13 to +0.85) | Small gain. Left out for now |
| `hurt` | Retired or withdrew in the last 30 days | +0.08 (-0.09 to +0.26) | -0.02 (-0.24 to +0.19) | Null |
| `favorites-curve` | Let heavy favorites follow a different curve | -0.07 (-0.20 to +0.05) | +0.03 (-0.08 to +0.13) | Null |
| `fit-3-seasons` | Fit the weights on 3 seasons, not 5 | +0.04 (-0.12 to +0.19) | +0.01 (-0.08 to +0.10) | Null |
| `fit-10-seasons` | On 10 | -0.00 (-0.16 to +0.16) | -0.04 (-0.14 to +0.05) | Null |

**Two ideas helped a little.** A long break and past meetings each gained about half a thousandth for the men, clearly above zero. Together they gain about as much as both apart, 1.03 and 0.61, in 10 of 12 seasons on each tour. With about 20 ideas tried on each tour, some would look good by luck, and 2023-2026 is used up, so we have not added them. A [private live comparison](../docs/tennis-challenger.md) now tests both together.

**How fast surface differences change hardly matters.** The women's setting is about 30 times the men's, but each tour scores the same with the other's. The data cannot tell them apart, so do not read anything into the difference.

**`newcomer-average` is not a test of much.** Moving where newcomers start hardly changes anything, because what matters is how far the others have moved from it.

## How wide the ranges should be

See [docs/tennis-ranges.md](../docs/tennis-ranges.md). In short, real error about players was 1.06 times what the ratings claim for the men on the practice seasons, and about 1.5 times for the women, in luck as well, so the women's are scaled by 1.5. A later check on invented tours showed that ranges were too narrow for another reason, a slope pulled down by our own errors, and fixed it. No probability changed.

## The follow-up, and a live comparison

On 2027-01-02 we looked closer at three weak spots of the ranges, and began a live test of the best lead. Nothing published changed.

| Question | Found | Result |
|---|---|---|
| `breaks`: are we more wrong after a long break? | Players do a little worse than their rating in their first match back (men by 2.3 points, then 3.2 since 2023; women by 0.8, then 1.5). The extra doubt is small and unclear | A wider range is saved privately, not adopted |
| Put the range around the gap itself, not around the probability | On the invented tours it held the truth 81% of the time for the men and 72% for the women, against 82% and 79% | **Worse.** Dropped, and not kept in the code |
| `grass`: are ranges too wide on grass? | On margins yes (0.83 and 0.77 in practice), on wins not clearly | Left alone |
| `tails`: are big surprises more common than we assume? | No. Real tails are thinner than in every invented tour | Left alone |
| `power`: can live results confirm `layoff-and-meetings`? | Three seasons would show it about 45% of the time for the men and 25% for the women, if the gain is real | Saved privately each day, with [rules set beforehand](../docs/tennis-challenger.md) |

Details: [docs/tennis-ranges.md](../docs/tennis-ranges.md). `python experiments/tennis.py atp breaks` reruns one, and so on.

## Against betting odds

On the last eight Grand Slams, 2025 and 2026, closing odds scored 0.5270 for the men and we scored 0.5586 (953 matches). For the women it was 0.5294 and 0.5369 (965). From a coin flip to the odds, that is 81% and 95% of the way. Other events may differ: our source has odds for few of them.

## Ideas nobody has tried yet

- Challenger and ITF results, which would help most in qualifying and early rounds. AcesAPI does not have them.
- Wider ranges for men with 10 to 49 matches ([why](../docs/tennis-ranges.md)).
- Serve and return statistics, or the speed of each court.
- Learning from matches that ended in a retirement.
