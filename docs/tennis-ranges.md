# How wide the tennis ranges should be

Measured on 2027-01-02, after a review of the first version. [How to read the uncertainty](uncertainty.md) explains ranges in general.

**In short:** the ranges are built to hold the true chance 80% of the time. On invented tours, where the truth is known, they hold it about 80% of the time if our assumptions are right, and 70% to 78% if players change more suddenly, or luck is wilder, than we assume. On real matches, the average size of our error is about what the ranges claim. So read them as roughly 80%, and more likely a little narrow than wide.

**Be most careful after a break of over 60 days.** There the range held the truth only 71% to 74% of the time even on the best invented tours, mostly because a player who was away is often worse than their rating says ([more](#after-a-long-break)).

## Three questions, and what can answer each

1. **Is the average size of our error right?** Real matches can say. If we have a player wrong, their later matches miss in the same direction ([method](uncertainty.md#how-we-check-the-ranges)).
2. **Does a range hold the true chance 80% of the time?** Real matches cannot say, because nobody sees a true chance, and one result is not enough to show it. Only invented matches can.
3. **Do doubts about injuries or an unnamed surface fit inside the range?** No. We leave them out, and matches we have never seen, such as Challenger events.

## What the review changed

| | Before | Now |
|---|---|---|
| Points turned into log-odds with | the fitted weight | the slope that the size of luck implies (`chance` in `nocap/tennis/predictor.py`) |
| Invented men's tour, range holds the truth | 72% to 75% | 81% |
| Invented women's tour | 69% to 70% | 79% |
| Typical range since 2023, men | 32 points wide | 35 |
| Typical range since 2023, women | 37 | 39 |
| Closing odds inside, men's Grand Slams | 95.2% | 94.6% |
| Closing odds inside, women's | 98.1% | 98.3% |

**No probability changed.** The fitted weight is pulled down by our own errors about players, so using it made ranges too narrow. The new slope has nothing to tune. Ranges for best of five got a little narrower, and the others wider.

**Problems in the check itself, all fixed:**

- **Seasons leaked.** A match late in 2022 could be paired with one of 2023. That was so for 130 women's pairs of 201,847 and no men's, and moved the result from 1.030 to 1.029. Both matches must now be in the seasons tested.
- **Rematches counted twice,** once for each player. They are now one pair.
- **Matches of one tournament hide our error about who wins.** The winner plays on, against another winner. Both are probably a bit better than we thought, so the two errors cancel. The invented tours show it clearly: there the answer should be about 1, and is about 0. So the fair row for wins is "Another tournament".

We kept the sizes of the error, 1.0 for the men and 1.5 for the women. The women's 1.5 is not a special correction for some players: their luck is also about 1.5 times what the settings say (the second line under each title), so every variance is off by one factor, and it cancels in the range. It holds in every group below with enough matches, except perhaps on grass.

## Real matches

Shared error is the real error over the claimed one, as variances: 1 is right, and 2 means ranges should be 1.4 times as wide. Brackets are 95% intervals from redrawing seasons, and four seasons are few. A star marks rows with too few matches, or too wide an interval, to mean much. Seasons since 2023 were examined before, so they are not a clean test. The live record will be the next one.

### Men

#### ATP, 2011-2022 (practice seasons)

30,454 matches, 0.4% of them with no later match within 28 days. The rule that both matches must be in these seasons removes 0 pairs and moves margins from 1.061 to 1.061.

Typical gap 19.4 points, weight 1.79, and misses squared over what we expect 0.955.

| First match of the pair | Matches | Pairs | Margins | Wins | Typical range, points wide |
|---|---|---|---|---|---|
| **All** | 30,454 | 220,765 | 1.06 (0.95 to 1.16) | 0.96 (0.89 to 1.04) | 33 |
| Draw: main | 29,235 | 215,165 | 1.04 (0.94 to 1.13) | 0.97 (0.90 to 1.05) | 33 |
| Draw: qualifying | 1,219 | 5,600 | too few | too few | 43 |
| Surface: clay | 9,473 | 76,849 | 1.12 (0.88 to 1.37) | 1.06 (0.87 to 1.25) | 34 |
| Surface: grass | 3,495 | 24,634 | 0.82 (0.75 to 0.89) | 0.78 (0.55 to 0.98) | 38 |
| Surface: hard | 17,458 | 119,054 | 1.09 (0.97 to 1.21) | 0.94 (0.80 to 1.10) | 32 |
| Surface: unknown | 28 | 228 | too few | too few | 36 |
| Format: best of five | 5,729 | 33,123 | 0.71 (0.51 to 0.92) | 0.84 (0.56 to 1.15) | 35 |
| Format: best of three | 24,725 | 187,642 | 1.11 (0.99 to 1.22) | 0.98 (0.88 to 1.08) | 33 |
| Matches before (the less experienced player): 0 | 687 | 2,631 | 1.40 (0.39 to 2.05)* | 0.43 (-0.50 to 0.96)* | 45 |
| Matches before (the less experienced player): 1 to 9 | 3,223 | 15,498 | 1.09 (0.76 to 1.41) | 0.69 (0.30 to 1.15) | 40 |
| Matches before (the less experienced player): 10 to 49 | 7,539 | 49,543 | 1.31 (1.09 to 1.52) | 1.16 (0.90 to 1.47) | 35 |
| Matches before (the less experienced player): 50 or more | 19,005 | 153,093 | 0.92 (0.82 to 1.02) | 0.94 (0.79 to 1.07) | 32 |
| Longest break: 60 days or less | 26,767 | 201,490 | 1.03 (0.93 to 1.12) | 0.95 (0.88 to 1.03) | 33 |
| Longest break: over 60 days | 3,687 | 19,275 | 1.27 (1.01 to 1.50) | 1.03 (0.69 to 1.31) | 39 |
| How sure the ratings are: most | 10,152 | 85,138 | 0.90 (0.65 to 1.12) | 0.96 (0.74 to 1.14) | 29 |
| How sure the ratings are: middle | 10,151 | 76,700 | 1.02 (0.95 to 1.09) | 1.03 (0.83 to 1.23) | 34 |
| How sure the ratings are: least | 10,151 | 58,927 | 1.18 (1.05 to 1.29) | 0.91 (0.84 to 0.99) | 40 |

| Which later matches count | Matches with one | Pairs | Margins | Wins |
|---|---|---|---|---|
| All, 7 days | 29,707 | 76,675 | 1.17 (1.07 to 1.27) | 0.81 (0.65 to 1.00) |
| All, 14 days | 30,108 | 126,802 | 1.14 (0.99 to 1.27) | 0.93 (0.75 to 1.12) |
| All, 28 days | 30,326 | 220,765 | 1.06 (0.95 to 1.16) | 0.96 (0.89 to 1.04) |
| All, 56 days | 30,392 | 392,019 | 1.02 (0.91 to 1.11) | 0.99 (0.93 to 1.07) |
| Both in a main draw | 29,113 | 213,056 | 1.04 (0.94 to 1.14) | 0.98 (0.90 to 1.06) |
| Same tournament | 28,690 | 49,303 | 1.19 (1.04 to 1.37) | 0.53 (0.29 to 0.79) |
| Another tournament | 27,809 | 171,462 | 1.02 (0.87 to 1.17) | 1.10 (0.99 to 1.19) |
| Another tournament, both in a main draw | 26,918 | 166,092 | 0.98 (0.87 to 1.09) | 1.09 (0.99 to 1.19) |
| Each player's next match only | 30,326 | 53,112 | 1.02 (0.81 to 1.24) | 0.54 (0.32 to 0.80) |

Robustness, margins: leaving out one season at a time gives 1.02 to 1.09. Redrawing whole tournaments instead of seasons gives 0.91 to 1.22.

Robustness, wins: leaving out one season at a time gives 0.94 to 0.98. Redrawing whole tournaments instead of seasons gives 0.75 to 1.15.

#### ATP, 2023-2026 (later seasons)

15,426 matches, 0.4% of them with no later match within 28 days. The rule that both matches must be in these seasons removes 0 pairs and moves margins from 1.055 to 1.055.

Typical gap 16.4 points, weight 1.66, and misses squared over what we expect 0.954.

| First match of the pair | Matches | Pairs | Margins | Wins | Typical range, points wide |
|---|---|---|---|---|---|
| **All** | 15,426 | 106,098 | 1.06 (0.96 to 1.13) | 0.90 (0.79 to 1.03) | 35 |
| Draw: main | 10,376 | 82,343 | 0.97 (0.86 to 1.08) | 0.89 (0.77 to 1.02) | 33 |
| Draw: qualifying | 5,050 | 23,755 | 1.20 (1.14 to 1.25) | 0.93 (0.82 to 1.04) | 40 |
| Surface: clay | 4,718 | 33,174 | 1.17 (0.97 to 1.43) | 0.89 (0.75 to 1.06) | 36 |
| Surface: grass | 1,959 | 14,399 | 0.58 (0.41 to 0.74) | 0.49 (0.17 to 0.81) | 40 |
| Surface: hard | 8,749 | 58,525 | 1.15 (1.00 to 1.31) | 1.07 (0.89 to 1.32) | 33 |
| Format: best of five | 1,947 | 11,658 | 0.83 (0.45 to 1.25) | 0.58 (0.24 to 0.87) | 37 |
| Format: best of three | 13,479 | 94,440 | 1.07 (0.99 to 1.16) | 0.93 (0.84 to 1.05) | 35 |
| Matches before (the less experienced player): 0 | 375 | 1,339 | 0.51 (0.12 to 0.94)* | -0.37 (-0.86 to 0.35)* | 46 |
| Matches before (the less experienced player): 1 to 9 | 1,890 | 7,865 | 1.09 (0.85 to 1.42) | 0.62 (0.19 to 0.92) | 43 |
| Matches before (the less experienced player): 10 to 49 | 4,332 | 26,074 | 1.37 (1.06 to 1.72) | 1.15 (0.72 to 1.56) | 38 |
| Matches before (the less experienced player): 50 or more | 8,829 | 70,820 | 0.89 (0.81 to 0.96) | 0.89 (0.76 to 1.01) | 33 |
| Longest break: 60 days or less | 13,644 | 98,289 | 1.03 (0.93 to 1.12) | 0.89 (0.77 to 0.98) | 34 |
| Longest break: over 60 days | 1,782 | 7,809 | 1.24 (0.96 to 1.54) | 0.98 (0.51 to 1.54)* | 41 |
| How sure the ratings are: most | 5,142 | 43,003 | 0.80 (0.65 to 0.98) | 0.87 (0.62 to 1.13) | 31 |
| How sure the ratings are: middle | 5,142 | 37,573 | 1.21 (1.06 to 1.36) | 1.02 (0.91 to 1.12) | 35 |
| How sure the ratings are: least | 5,142 | 25,522 | 1.07 (0.86 to 1.22) | 0.83 (0.63 to 1.05) | 42 |

| Which later matches count | Matches with one | Pairs | Margins | Wins |
|---|---|---|---|---|
| All, 7 days | 15,100 | 36,977 | 1.24 (1.03 to 1.38) | 0.77 (0.58 to 0.90) |
| All, 14 days | 15,280 | 61,730 | 1.09 (1.03 to 1.16) | 0.80 (0.74 to 0.89) |
| All, 28 days | 15,368 | 106,098 | 1.06 (0.96 to 1.13) | 0.90 (0.79 to 1.03) |
| All, 56 days | 15,402 | 193,561 | 1.03 (0.93 to 1.14) | 0.97 (0.74 to 1.21) |
| Both in a main draw | 10,339 | 73,895 | 0.99 (0.88 to 1.11) | 0.88 (0.76 to 1.02) |
| Same tournament | 14,752 | 26,749 | 1.32 (1.10 to 1.55) | 0.62 (0.43 to 0.82) |
| Another tournament | 13,142 | 79,349 | 0.93 (0.86 to 1.05) | 1.03 (0.96 to 1.12) |
| Another tournament, both in a main draw | 9,514 | 57,090 | 0.96 (0.86 to 1.08) | 1.06 (0.94 to 1.27) |
| Each player's next match only | 15,368 | 26,349 | 0.92 (0.79 to 1.07) | 0.37 (0.17 to 0.51) |

Robustness, margins: leaving out one season at a time gives 1.02 to 1.11. Redrawing whole tournaments instead of seasons gives 0.86 to 1.27.

Robustness, wins: leaving out one season at a time gives 0.85 to 0.96. Redrawing whole tournaments instead of seasons gives 0.66 to 1.15.

### Women

#### WTA, 2011-2022 (practice seasons)

30,446 matches, 0.6% of them with no later match within 28 days. The rule that both matches must be in these seasons removes 130 pairs and moves margins from 1.030 to 1.029.

Typical gap 22.6 points, weight 1.36, and misses squared over what we expect 1.451.

| First match of the pair | Matches | Pairs | Margins | Wins | Typical range, points wide |
|---|---|---|---|---|---|
| **All** | 30,446 | 201,717 | 1.03 (0.96 to 1.10) | 0.82 (0.72 to 0.92) | 39 |
| Draw: main | 29,052 | 194,558 | 1.03 (0.96 to 1.10) | 0.83 (0.72 to 0.93) | 39 |
| Draw: qualifying | 1,394 | 7,159 | too few | too few | 49 |
| Surface: clay | 8,738 | 60,240 | 0.99 (0.89 to 1.10) | 0.80 (0.70 to 0.91) | 41 |
| Surface: grass | 3,214 | 20,751 | 0.87 (0.65 to 1.08) | 0.67 (0.44 to 0.89) | 41 |
| Surface: hard | 18,068 | 118,479 | 1.10 (1.02 to 1.19) | 0.88 (0.77 to 0.99) | 38 |
| Surface: unknown | 426 | 2,247 | 0.44 (-0.05 to 1.13)* | 0.18 (-0.78 to 1.34)* | 45 |
| Format: best of three | 30,446 | 201,717 | 1.03 (0.96 to 1.10) | 0.82 (0.72 to 0.92) | 39 |
| Matches before (the less experienced player): 0 | 782 | 2,831 | 0.76 (0.47 to 1.03) | 0.17 (-0.25 to 0.59) | 58 |
| Matches before (the less experienced player): 1 to 9 | 3,700 | 15,877 | 1.02 (0.79 to 1.26) | 0.48 (0.24 to 0.68) | 50 |
| Matches before (the less experienced player): 10 to 49 | 8,342 | 50,203 | 1.16 (1.01 to 1.33) | 0.86 (0.70 to 1.03) | 42 |
| Matches before (the less experienced player): 50 or more | 17,622 | 132,806 | 0.97 (0.86 to 1.10) | 0.93 (0.74 to 1.12) | 37 |
| Longest break: 60 days or less | 26,569 | 183,171 | 1.00 (0.93 to 1.05) | 0.84 (0.73 to 0.95) | 38 |
| Longest break: over 60 days | 3,877 | 18,546 | 1.15 (1.01 to 1.35) | 0.72 (0.50 to 1.00) | 49 |
| How sure the ratings are: most | 10,149 | 80,600 | 0.92 (0.77 to 1.04) | 0.86 (0.64 to 1.03) | 35 |
| How sure the ratings are: middle | 10,148 | 71,972 | 1.01 (0.91 to 1.12) | 0.98 (0.79 to 1.16) | 40 |
| How sure the ratings are: least | 10,149 | 49,145 | 1.09 (0.99 to 1.22) | 0.67 (0.57 to 0.80) | 48 |

| Which later matches count | Matches with one | Pairs | Margins | Wins |
|---|---|---|---|---|
| All, 7 days | 29,575 | 71,719 | 1.04 (0.97 to 1.14) | 0.45 (0.35 to 0.55) |
| All, 14 days | 30,012 | 117,905 | 1.05 (0.97 to 1.13) | 0.67 (0.56 to 0.77) |
| All, 28 days | 30,261 | 201,717 | 1.03 (0.96 to 1.10) | 0.82 (0.72 to 0.92) |
| All, 56 days | 30,319 | 364,424 | 0.95 (0.91 to 1.00) | 0.81 (0.76 to 0.88) |
| Both in a main draw | 28,869 | 191,887 | 1.03 (0.96 to 1.10) | 0.82 (0.72 to 0.93) |
| Same tournament | 28,553 | 49,977 | 1.02 (0.93 to 1.14) | 0.24 (0.15 to 0.35) |
| Another tournament | 26,683 | 151,740 | 1.03 (0.95 to 1.11) | 1.06 (0.95 to 1.17) |
| Another tournament, both in a main draw | 25,546 | 144,522 | 1.02 (0.94 to 1.11) | 1.06 (0.94 to 1.18) |
| Each player's next match only | 30,261 | 51,938 | 0.94 (0.84 to 1.05) | 0.34 (0.24 to 0.47) |

Robustness, margins: leaving out one season at a time gives 1.01 to 1.05. Redrawing whole tournaments instead of seasons gives 0.92 to 1.15.

Robustness, wins: leaving out one season at a time gives 0.79 to 0.84. Redrawing whole tournaments instead of seasons gives 0.67 to 0.97.

#### WTA, 2023-2026 (later seasons)

21,937 matches, 0.6% of them with no later match within 28 days. The rule that both matches must be in these seasons removes 0 pairs and moves margins from 0.978 to 0.978.

Typical gap 20.7 points, weight 1.41, and misses squared over what we expect 1.484.

| First match of the pair | Matches | Pairs | Margins | Wins | Typical range, points wide |
|---|---|---|---|---|---|
| **All** | 21,937 | 153,288 | 0.98 (0.80 to 1.12) | 0.78 (0.60 to 0.90) | 39 |
| Draw: main | 15,244 | 114,796 | 0.95 (0.82 to 1.02) | 0.82 (0.69 to 0.93) | 37 |
| Draw: qualifying | 6,693 | 38,492 | 1.03 (0.76 to 1.29) | 0.71 (0.45 to 0.85) | 44 |
| Surface: clay | 7,444 | 53,092 | 0.94 (0.64 to 1.18) | 0.69 (0.45 to 0.87) | 40 |
| Surface: grass | 2,310 | 17,355 | 0.81 (0.70 to 0.86) | 0.72 (0.58 to 0.81) | 40 |
| Surface: hard | 11,599 | 79,905 | 1.04 (0.88 to 1.16) | 0.87 (0.64 to 1.02) | 37 |
| Surface: unknown | 584 | 2,936 | 1.32 (0.92 to 2.80)* | 0.89 (0.54 to 1.56)* | 45 |
| Format: best of three | 21,937 | 153,288 | 0.98 (0.80 to 1.12) | 0.78 (0.60 to 0.90) | 39 |
| Matches before (the less experienced player): 0 | 729 | 2,760 | 1.20 (0.31 to 2.19)* | 0.62 (-0.36 to 1.66)* | 58 |
| Matches before (the less experienced player): 1 to 9 | 2,975 | 13,595 | 1.08 (0.88 to 1.25) | 0.72 (0.45 to 0.93) | 50 |
| Matches before (the less experienced player): 10 to 49 | 5,996 | 37,607 | 0.89 (0.83 to 0.96) | 0.78 (0.68 to 0.90) | 41 |
| Matches before (the less experienced player): 50 or more | 12,237 | 99,326 | 0.96 (0.79 to 1.05) | 0.82 (0.62 to 0.91) | 36 |
| Longest break: 60 days or less | 19,297 | 140,009 | 0.96 (0.77 to 1.12) | 0.80 (0.60 to 0.95) | 38 |
| Longest break: over 60 days | 2,640 | 13,279 | 1.05 (0.86 to 1.20) | 0.66 (0.58 to 0.73) | 49 |
| How sure the ratings are: most | 7,313 | 59,782 | 0.94 (0.88 to 1.00) | 0.91 (0.68 to 1.06) | 35 |
| How sure the ratings are: middle | 7,312 | 56,789 | 0.92 (0.65 to 1.06) | 0.77 (0.48 to 0.96) | 40 |
| How sure the ratings are: least | 7,312 | 36,717 | 1.03 (0.83 to 1.23) | 0.72 (0.62 to 0.84) | 48 |

| Which later matches count | Matches with one | Pairs | Margins | Wins |
|---|---|---|---|---|
| All, 7 days | 21,391 | 53,985 | 0.86 (0.74 to 0.96) | 0.41 (0.23 to 0.53) |
| All, 14 days | 21,670 | 89,187 | 0.94 (0.79 to 1.08) | 0.67 (0.49 to 0.81) |
| All, 28 days | 21,803 | 153,288 | 0.98 (0.80 to 1.12) | 0.78 (0.60 to 0.90) |
| All, 56 days | 21,861 | 277,663 | 0.88 (0.77 to 0.98) | 0.74 (0.62 to 0.84) |
| Both in a main draw | 15,117 | 97,633 | 1.00 (0.84 to 1.09) | 0.82 (0.63 to 0.96) |
| Same tournament | 20,842 | 37,407 | 0.87 (0.68 to 1.03) | 0.36 (0.14 to 0.56) |
| Another tournament | 19,362 | 115,881 | 1.03 (0.86 to 1.16) | 0.96 (0.79 to 1.06) |
| Another tournament, both in a main draw | 13,360 | 72,964 | 1.06 (0.88 to 1.17) | 1.00 (0.78 to 1.12) |
| Each player's next match only | 21,803 | 37,676 | 0.75 (0.48 to 0.96) | 0.34 (0.08 to 0.53) |

Robustness, margins: leaving out one season at a time gives 0.91 to 1.05. Redrawing whole tournaments instead of seasons gives 0.84 to 1.13.

Robustness, wins: leaving out one season at a time gives 0.73 to 0.86. Redrawing whole tournaments instead of seasons gives 0.61 to 0.95.

**What stands out:**

- **Grass** ranges may be too wide, for both tours.
- **Players with 10 to 49 matches** are the men we know less well than we claim: 1.31 and 1.37 on margins.
- **After a long break,** men's errors are about a quarter larger than claimed.
- **Qualifying** is somewhat worse for the men (1.20). It starts in 2022, and most of those players come from events we never see.

## Invented matches

`experiments/tennis_ranges.py` invents ten seasons: 300 players with true levels that change, knockouts where winners play on and better players enter more often, and four Grand Slams a year. The live code rates the players and builds each range. We count the last four seasons of five such histories. Brackets are the lowest and highest of the five. "Shared error" is what the check above would report, on margins / on wins.

| Tour | Invented world | Range holds the true chance | Favorite truly worse | Truly better | Points wide | Shared error, another tournament | Same tournament |
|---|---|---|---|---|---|---|---|
| ATP | as claimed | 82% (80% to 83%) | 8% | 11% | 30 | 0.93 / 0.81 | 0.77 / -0.04 |
| ATP | 50% more real variance | 77% (77% to 78%) | 10% | 13% | 29 | 1.07 / 0.92 | 0.78 / -0.06 |
| ATP | long breaks | 81% (81% to 82%) | 8% | 11% | 30 | 0.92 / 0.80 | 0.79 / 0.04 |
| ATP | entries at random | 81% (80% to 83%) | 8% | 11% | 32 | 0.99 / 0.89 | 0.78 / 0.20 |
| ATP | sudden changes | 77% (76% to 78%) | 10% | 13% | 29 | 1.18 / 1.04 | 0.87 / -0.06 |
| ATP | rare clay and grass | 82% (80% to 83%) | 8% | 11% | 29 | 0.94 / 0.81 | 0.77 / -0.04 |
| ATP | heavy tails | 71% (69% to 71%) | 13% | 17% | 29 | 0.91 / 1.31 | 0.72 / 0.06 |
| ATP | normal luck | 86% (86% to 87%) | 6% | 8% | 31 | 0.89 / 0.62 | 0.72 / -0.10 |
| ATP | players closer together | 84% (83% to 85%) | 7% | 9% | 33 | 0.86 / 0.74 | 0.69 / -0.10 |
| ATP | players further apart | 80% (80% to 81%) | 8% | 12% | 29 | 0.93 / 0.81 | 0.64 / -0.07 |
| WTA | as claimed | 79% (78% to 80%) | 8% | 12% | 33 | 0.98 / 0.79 | 0.75 / -0.11 |
| WTA | 50% more real variance | 74% (73% to 75%) | 10% | 15% | 32 | 1.16 / 0.95 | 0.77 / -0.06 |
| WTA | long breaks | 80% (79% to 81%) | 8% | 12% | 33 | 1.00 / 0.78 | 0.82 / -0.00 |
| WTA | entries at random | 78% (78% to 79%) | 8% | 14% | 33 | 1.09 / 1.00 | 0.93 / 0.22 |
| WTA | sudden changes | 78% (77% to 78%) | 9% | 13% | 33 | 1.04 / 0.81 | 0.86 / -0.03 |
| WTA | rare clay and grass | 79% (79% to 81%) | 8% | 12% | 32 | 0.95 / 0.78 | 0.73 / -0.12 |
| WTA | heavy tails | 70% (69% to 70%) | 13% | 18% | 32 | 0.96 / 1.13 | 0.84 / 0.03 |
| WTA | normal luck | 84% (83% to 85%) | 7% | 9% | 33 | 0.95 / 0.64 | 0.79 / -0.10 |
| WTA | players closer together | 83% (82% to 84%) | 8% | 10% | 35 | 0.97 / 0.74 | 0.80 / -0.25 |
| WTA | players further apart | 78% (76% to 79%) | 9% | 13% | 32 | 1.00 / 0.81 | 0.63 / -0.06 |

| Tour | Matches, as claimed | Range holds the true chance | Favorite truly worse | Truly better | Points wide |
|---|---|---|---|---|---|
| ATP | best of five | 80% (79% to 80%) | 8% | 12% | 37 |
| ATP | best of three | 82% (81% to 83%) | 8% | 11% | 30 |
| ATP | a player with under 10 matches | 79% (77% to 82%) | 7% | 14% | 39 |
| ATP | a break of over 60 days | 71% (70% to 72%) | 8% | 21% | 36 |
| ATP | a break of 61 to 120 days | 75% (73% to 77%) | 8% | 17% | 36 |
| ATP | a break of over 120 days | 61% (59% to 62%) | 9% | 30% | 36 |
| ATP | hard | 82% (80% to 83%) | 7% | 11% | 29 |
| ATP | clay | 82% (81% to 84%) | 8% | 10% | 33 |
| ATP | grass | 82% (81% to 83%) | 8% | 10% | 35 |
| ATP | surest third | 82% (80% to 85%) | 7% | 10% | 26 |
| ATP | least sure third | 81% (80% to 81%) | 8% | 11% | 36 |
| ATP | favorite at 50% to 60% | 83% (81% to 84%) | 8% | 9% | 33 |
| ATP | favorite above 80% | 79% (77% to 80%) | 6% | 15% | 19 |
| WTA | best of three | 79% (78% to 80%) | 8% | 12% | 33 |
| WTA | a player with under 10 matches | 81% (80% to 82%) | 7% | 12% | 46 |
| WTA | a break of over 60 days | 74% (73% to 75%) | 6% | 20% | 45 |
| WTA | a break of 61 to 120 days | 78% (75% to 80%) | 6% | 16% | 43 |
| WTA | a break of over 120 days | 68% (65% to 72%) | 6% | 25% | 48 |
| WTA | hard | 79% (78% to 81%) | 8% | 13% | 32 |
| WTA | clay | 79% (77% to 82%) | 9% | 12% | 35 |
| WTA | grass | 79% (78% to 79%) | 9% | 12% | 36 |
| WTA | surest third | 77% (74% to 80%) | 8% | 16% | 29 |
| WTA | least sure third | 81% (80% to 81%) | 8% | 11% | 40 |
| WTA | favorite at 50% to 60% | 81% (81% to 82%) | 9% | 10% | 36 |
| WTA | favorite above 80% | 70% (64% to 76%) | 5% | 25% | 19 |

**Misses lean one way.** When the truth is outside, the favorite is more often better than the range says than worse, above all for favorites over 80%.

**Which invented tour is most like the real one?** Real shared errors on wins between tournaments (1.10 and 1.03 for the men, 1.06 and 0.96 for the women) sit between "as claimed" and "heavy tails", next to "sudden changes". That is why we say a little narrow is more likely than wide.

## After a long break

**The problem is mostly that we expect too much of the player, not that the range is too narrow.** In the invented tours, better players enter more often, so a player we stop seeing has often got worse. If they enter at random instead, the same ranges hold the truth 82% and 78% of the time after a break, not 71% and 74%:

| Tour | Invented world | Range | Range holds the true chance | Favorite truly worse | Truly better | Points wide |
|---|---|---|---|---|---|---|
| ATP | as claimed | now | 71% (70% to 72%) | 8% | 21% | 36 |
| ATP | as claimed | wider | 73% (71% to 75%) | 7% | 20% | 38 |
| ATP | long breaks | now | 69% (67% to 72%) | 9% | 22% | 36 |
| ATP | long breaks | wider | 72% (70% to 74%) | 8% | 21% | 38 |
| ATP | entries at random | now | 82% (80% to 82%) | 8% | 10% | 35 |
| ATP | entries at random | wider | 84% (83% to 85%) | 7% | 9% | 37 |
| ATP | sudden changes | now | 63% (62% to 64%) | 10% | 26% | 36 |
| ATP | sudden changes | wider | 66% (64% to 68%) | 10% | 24% | 38 |
| WTA | as claimed | now | 74% (73% to 75%) | 6% | 20% | 45 |
| WTA | as claimed | wider | 77% (76% to 78%) | 6% | 18% | 47 |
| WTA | long breaks | now | 74% (72% to 75%) | 7% | 19% | 45 |
| WTA | long breaks | wider | 77% (76% to 78%) | 6% | 17% | 47 |
| WTA | entries at random | now | 78% (76% to 79%) | 8% | 14% | 36 |
| WTA | entries at random | wider | 82% (81% to 83%) | 6% | 12% | 39 |
| WTA | sudden changes | now | 72% (70% to 73%) | 7% | 21% | 45 |
| WTA | sudden changes | wider | 75% (73% to 76%) | 6% | 19% | 47 |

"Wider" is a candidate: more variance for a player's first six matches back (14 points squared for the men and 22 for the women, less 10% after each match). It adds about 2 points of width and gains 2 to 4 points of coverage, which is not enough to fix it.

**Real matches say the same, more quietly.** After a break, men win less than their rating says in their first match back, by 2.3 points in 2011-2022 and 3.2 since. The women's shortfall is smaller, and not clear in 2011-2022. It is mostly gone by the second match. Our error also varies more, but not reliably so:

| First match back | Matches | Result against the rating, points | Claimed error squared | Extra error squared |
|---|---|---|---|---|
| Men, 2011-2022 | 4,428 | -2.27 (-3.13 to -1.31) | 81 | 10 (-14 to 39) |
| of those, off-season | 1,072 | -1.10 (-2.52 to 0.10) | 67 | -13 (-52 to 24) |
| of those, absent in season | 1,981 | -2.93 (-5.21 to -0.47) | 83 | 20 (-10 to 48) |
| of those, under 10 matches before | 1,375 | -2.23 (-3.94 to -0.45) | 114 | 52 (-37 to 170) |
| Men, 2023-2026 | 2,176 | -3.22 (-4.86 to -1.88) | 85 | 27 (18 to 37) |
| Women, 2011-2022 | 4,771 | -0.80 (-1.59 to 0.23) | 123 | 24 (-2 to 52) |
| of those, off-season | 1,168 | -1.92 (-3.03 to -0.72) | 80 | 30 (-20 to 85) |
| of those, absent in season | 2,098 | -1.38 (-3.22 to 0.86) | 142 | 15 (-16 to 61) |
| of those, under 10 matches before | 1,505 | 0.89 (-1.14 to 3.40) | 195 | 30 (-33 to 92) |
| Women, 2023-2026 | 3,050 | -1.54 (-3.05 to -0.14) | 132 | 1 (-29 to 40) |

- **"Absent" means absent from our data.** The player may have been hurt, resting, or playing Challenger events. We never assume an injury.
- **The data cannot say how fast the extra doubt fades.** Four speeds fit about equally well. The slowest fit best, by little.
- **The wider range is not adopted.** It brings 2011-2022 close to right (1.16 to 0.99 for men's first match back, 1.20 to 1.04 for women's), because it was chosen there. Since 2023 it helps the men (1.15 to 1.01) and overdoes the women (1.04 to 0.91).
- **So the better lead is the probability itself.** [The private challenger](tennis-challenger.md) lowers it after a break, and tries the wider range beside it.
- **Proposed wording, not yet used.** The tool warns after 90 days. From 60 days on, it could say: "*Name* has not completed a tour match since *date*. Players do a little worse than their rating in their first match back, and this range is probably too narrow."

`python experiments/tennis.py atp breaks` prints every row, for each of the first six matches back.

## On grass

**The ranges may be too wide on grass, but not surely enough to narrow them.** These pairs come from different tournaments, which is the fair comparison:

| First match | Seasons | Men: pairs | Margins | Wins | Women: pairs | Margins | Wins |
|---|---|---|---|---|---|---|---|
| Grass | 2011-2022 | 18,817 | 0.83 (0.72 to 0.95) | 1.04 (0.73 to 1.31) | 15,264 | 0.77 (0.49 to 1.00) | 0.80 (0.47 to 1.08) |
| Clay or hard, June and July | 2011-2022 | 15,193 | 0.92 (0.63 to 1.24) | 1.02 (0.42 to 1.56) | 13,265 | 1.18 (0.76 to 1.70) | 1.06 (0.57 to 1.60) |
| Clay or hard, other months | 2011-2022 | 137,452 | 1.06 (0.88 to 1.24) | 1.12 (0.97 to 1.24) | 123,211 | 1.05 (0.96 to 1.14) | 1.09 (0.96 to 1.22) |
| Grass | 2023-2026 | 10,873 | 0.43 (0.17 to 0.62) | 0.66 (0.01 to 1.12) | 13,294 | 0.74 (0.55 to 0.92) | 0.71 (0.65 to 0.80) |
| Clay or hard, June and July | 2023-2026 | 7,039 | 0.56 (-0.12 to 1.30) | 0.81 (0.32 to 1.41) | 11,942 | 1.08 (0.82 to 1.40) | 0.97 (0.43 to 1.51) |
| Clay or hard, other months | 2023-2026 | 61,437 | 1.09 (1.00 to 1.20) | 1.14 (1.00 to 1.31) | 90,645 | 1.07 (0.91 to 1.22) | 1.00 (0.86 to 1.08) |

- **Margins say too wide, on both tours and in both periods.** On wins, which the range is about, the men's practice seasons say about right.
- **The men's low number since 2023 may be about summer, not grass.** Their clay and hard matches in June and July are low too, though too few to be sure. The women's are not.
- **Our error about a player carries over from clay to grass less than we claim.** For first matches on clay and later ones on grass, margins give 0.57 and 0.23 for the men, and 0.66 and 0.81 for the women.

`python experiments/tennis.py atp grass` prints every pair of surfaces.

## Extreme results

**Real results have thinner tails than any tour we invented, so "heavy tails" is a worst case and not a likely one.** This is how often a result misses by more than so many typical misses:

| Matches | Beyond 2 | Beyond 2.5 | Beyond 3 | Kurtosis |
|---|---|---|---|---|
| Real men, 2011-2022 | 3.40% | 0.68% | 0.11% | 2.53 |
| Real men, 2023-2026 | 2.97% | 0.71% | 0.11% | 2.44 |
| Real women, 2011-2022 | 3.32% | 0.57% | 0.05% | 2.47 |
| Real women, 2023-2026 | 3.17% | 0.56% | 0.04% | 2.42 |
| Invented, as claimed (logistic luck), men / women | 5.03% / 4.98% | 2.02% / 1.94% | 0.78% / 0.77% | 4.05 / 4.00 |
| Invented, normal luck | 4.57% / 4.56% | 1.25% / 1.22% | 0.27% / 0.26% | 3.00 / 2.98 |
| Invented, heavy tails | 4.26% / 4.27% | 2.33% / 2.34% | 1.40% / 1.38% | 30 / 29 |

- **Partly, this is how we count.** A share of games cannot go beyond 100%, and the points for winning split results into two groups. So thin tails here do not prove that luck in who wins is as mild.
- **It holds on every surface and for both lengths.** Heavy favorites are the exception: when the favorite was above 80%, kurtosis was 3.9 to 4.5. Most of those results are near what we expect, and the few upsets are far off.
- **We keep the logistic curve.** With normal luck, the same ranges would hold the truth 86% and 84% of the time, so the change would only matter if we wanted narrower ranges.

`python experiments/tennis.py atp tails` prints each surface, length, and kind of match.

## Against closing odds

On eight Grand Slams, the odds and our probability differ more where we say we know less: typically 4 points for the best-known men and 7 for the least known, and 4 and 5 for the women. The odds are not the truth, and share much of our information, so no range is set by them. Our source has hardly any odds outside Grand Slams.

## Run it again

```bash
python experiments/tennis_ranges.py 5 # invented tours, five histories each. Needs no data, and takes about three minutes
python experiments/tennis.py atp breaks   # or grass, or tails. Needs the history
python scripts/ranges.py atp          # real matches, or wta. Needs the history
python scripts/odds.py atp            # closing odds
```
