# How wide the tennis ranges should be

Measured on 2027-01-02, after a review of the first version. [How to read the uncertainty](uncertainty.md) explains ranges in general.

**In short:** the ranges are built to hold the true chance 80% of the time. On invented tours, where the truth is known, they hold it about 80% of the time if our assumptions are right, and 69% to 77% if players change more suddenly, or luck is wilder, than we assume. On real matches, the average size of our error is about what the ranges claim. So read them as roughly 80%, and more likely a little narrow than wide.

**Be most careful after a break of over 60 days.** There the range held the truth only 71% to 74% of the time even on the best invented tours.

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

`experiments/tennis_ranges.py` invents ten seasons: 300 players with true levels that change, knockouts where winners play on and better players enter more often, and four Grand Slams a year. The live code rates the players and builds each range. We count the last four seasons, three times over. "Shared error" is what the check above would report, on margins / on wins.

| Tour | Invented world | Range holds the true chance | Favorite truly worse | Truly better | Points wide | Shared error, another tournament | Same tournament |
|---|---|---|---|---|---|---|---|
| ATP | as claimed | 81% | 8% | 11% | 30 | 0.91 / 0.84 | 0.77 / -0.07 |
| ATP | 50% more real variance | 77% | 9% | 13% | 29 | 1.03 / 0.89 | 0.75 / -0.10 |
| ATP | long breaks | 81% | 8% | 11% | 30 | 0.95 / 0.83 | 0.81 / 0.04 |
| ATP | sudden changes | 76% | 10% | 13% | 29 | 1.17 / 1.02 | 0.94 / -0.01 |
| ATP | rare clay and grass | 81% | 8% | 11% | 29 | 0.91 / 0.80 | 0.76 / -0.07 |
| ATP | heavy tails | 70% | 13% | 17% | 29 | 0.94 / 1.34 | 0.74 / 0.09 |
| ATP | normal luck | 86% | 6% | 8% | 31 | 0.91 / 0.64 | 0.70 / -0.14 |
| ATP | players closer together | 84% | 7% | 9% | 33 | 0.87 / 0.75 | 0.73 / -0.07 |
| ATP | players further apart | 80% | 7% | 12% | 29 | 0.95 / 0.83 | 0.61 / -0.08 |
| WTA | as claimed | 79% | 8% | 12% | 33 | 0.99 / 0.78 | 0.72 / -0.14 |
| WTA | 50% more real variance | 74% | 10% | 15% | 32 | 1.13 / 0.93 | 0.80 / -0.06 |
| WTA | long breaks | 80% | 8% | 11% | 33 | 1.02 / 0.77 | 0.85 / 0.03 |
| WTA | sudden changes | 78% | 9% | 13% | 33 | 1.01 / 0.79 | 0.90 / -0.06 |
| WTA | rare clay and grass | 80% | 8% | 12% | 32 | 0.95 / 0.78 | 0.69 / -0.15 |
| WTA | heavy tails | 69% | 13% | 18% | 32 | 0.96 / 1.13 | 0.85 / 0.03 |
| WTA | normal luck | 84% | 6% | 9% | 34 | 0.95 / 0.63 | 0.78 / -0.07 |
| WTA | players closer together | 83% | 8% | 9% | 35 | 0.97 / 0.71 | 0.78 / -0.24 |
| WTA | players further apart | 78% | 9% | 14% | 32 | 0.97 / 0.79 | 0.66 / -0.04 |

| Tour | Matches, as claimed | Range holds the true chance | Favorite truly worse | Truly better | Points wide |
|---|---|---|---|---|---|
| ATP | best of five | 80% | 9% | 12% | 36 |
| ATP | best of three | 82% | 8% | 11% | 30 |
| ATP | a player with under 10 matches | 80% | 7% | 13% | 39 |
| ATP | a break of over 60 days | 71% | 8% | 21% | 36 |
| ATP | grass | 81% | 8% | 10% | 35 |
| ATP | surest third | 82% | 7% | 11% | 26 |
| ATP | least sure third | 81% | 8% | 11% | 36 |
| ATP | favorite at 50% to 60% | 83% | 8% | 9% | 33 |
| ATP | favorite above 80% | 79% | 6% | 14% | 19 |
| WTA | best of three | 79% | 8% | 12% | 33 |
| WTA | a player with under 10 matches | 81% | 7% | 12% | 46 |
| WTA | a break of over 60 days | 74% | 6% | 20% | 45 |
| WTA | grass | 79% | 9% | 12% | 36 |
| WTA | surest third | 78% | 7% | 15% | 29 |
| WTA | least sure third | 81% | 8% | 11% | 40 |
| WTA | favorite at 50% to 60% | 81% | 9% | 10% | 36 |
| WTA | favorite above 80% | 72% | 5% | 23% | 19 |

**Misses lean one way.** When the truth is outside, the favorite is more often better than the range says than worse, above all for favorites over 80%.

**Which invented tour is most like the real one?** Real shared errors on wins between tournaments (1.10 and 1.03 for the men, 1.06 and 0.96 for the women) sit between "as claimed" and "heavy tails", next to "sudden changes". That is why we say a little narrow is more likely than wide.

## Against closing odds

On eight Grand Slams, the odds and our probability differ more where we say we know less: typically 4 points for the best-known men and 7 for the least known, and 4 and 5 for the women. The odds are not the truth, and share much of our information, so no range is set by them. Our source has hardly any odds outside Grand Slams.

## Run it again

```bash
python experiments/tennis_ranges.py   # invented tours. Needs no data, and takes about a minute
python scripts/ranges.py atp          # real matches, or wta. Needs the history
python scripts/odds.py atp            # closing odds
```
