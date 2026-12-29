# Baseball experiments

What we tried for the baseball models, including what failed. Read this before you test an idea, and add yours when you are done, whatever it found.

## How we test an idea

Ideas are chosen on 2005-2014 with `python scripts/tune.py`, which never loads later seasons. The 2015-2026 scores are already public, so do not choose by them. The 2027 season is the next clean test. [How models are tested](../docs/evaluation.md) has the full method.

These early tests were one-off analyses. Unlike the [college experiments](cbb.md), they have no command to rerun them.

## Win probability

Log loss on 27,621 games from 2015-2026. Lower is better.

| Idea | Result | Verdict |
|---|---|---|
| Team runs plus both starting pitchers, rated once a year | 0.6812 | Replaced by the next row |
| Move teams every day on final scores | 0.6777 | Kept: the default. It gains 3.4 thousandths (2.5 to 4.3) and helped in all 12 seasons, though barely in 2020 and 2026 |
| Move teams and pitchers every day on box scores | 0.6769 | A little better, but we have no free source of box scores that we may use |
| The default, averaged with wins and losses (Elo) | 0.6779 | Null: no better than the default alone |
| Wins and losses only (Elo), every day | 0.6793 | Worse, though it beats the 0.6910 baseline |

Daily scores were tuned on 2005-2014, where rating once a year scored 0.6831 and box scores every day 0.6799:

| Idea | Result, 2005-2014 | Verdict |
|---|---|---|
| Runs, with wins beyond 5 capped, moving a team by 0.006 of the surprise | 0.6809 | Kept |
| Cap at 8 | 0.6809 | Null |
| Move by 0.010 | 0.6811 | Slightly worse. We did not try less than 0.006 |
| Move by 0.015 or 0.020 | Worse | Worse |
| Mix in hits, at 35% or 70% | 0.6810 or worse | Null: hits add nothing to runs |

## The range around a probability

| Idea | What we found | Verdict |
|---|---|---|
| Wider ranges from August on | When ratings moved once a year, August ranges held 76% of win totals with one width all year. With daily ratings the difference is smaller. We chose the date by looking at the test seasons too, so the published check is slightly flattering | Kept |
| Split the season at an earlier month | No help | Null |
| Wider ranges for pitchers with short records | They were no harder to pin down than veterans | Null |
| Wider ranges for star pitchers | They looked twice as uncertain, but that was a bias: ratings pull them too far toward average | Null |
| Wider ranges after roster turnover | About one point, which could be chance, and we have no source for new rosters | Null |
| Wider ranges when starters are unnamed | A small effect | Kept |

## Not tried yet

- **Separate starters from the bullpen** with Retrosheet play-by-play files.
- **Mark down pitchers with no earlier starts.** In 2005-2014 their teams won about 3 points less often than the model expected.
- **Stretch ratings for star pitchers,** to fix the bias above.
