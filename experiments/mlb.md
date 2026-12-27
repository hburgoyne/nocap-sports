# Baseball experiments

What we tried for the baseball models, including what failed. Read this before you test an idea, and add yours when you are done, whatever it found.

## How we test an idea

Ideas are chosen on 2005-2014 with `python scripts/tune.py`, which never loads later seasons. The 2015-2026 scores are already public, so do not choose by them. The 2027 season is the next clean test. [How models are tested](../docs/evaluation.md) has the full method.

These early tests were one-off analyses. Unlike the [college experiments](cbb.md), they have no command to rerun them.

## Win probability

Log loss on 27,621 games from 2015-2026. Lower is better.

| Idea | Result | Verdict |
|---|---|---|
| Team runs plus both starting pitchers | 0.6812 | Kept: the default |
| Average two models | 0.6817 | Null: no better than the default alone |
| Wins and losses only (Elo) | 0.6834 | Worse, though it beats the 0.6910 baseline |
| Update ratings after every game | 0.6769 | Better, but we have no source for daily results that we may use |

## The range around a probability

| Idea | What we found | Verdict |
|---|---|---|
| Wider ranges from August on | With one width all year, August ranges held 76% of win totals, not 80%. We chose the date by looking at the test seasons too, so the published check is slightly flattering | Kept |
| Split the season at an earlier month | No help | Null |
| Wider ranges for pitchers with short records | They were no harder to pin down than veterans | Null |
| Wider ranges for star pitchers | They looked twice as uncertain, but that was a bias: ratings pull them too far toward average | Null |
| Wider ranges after roster turnover | About one point, which could be chance, and we have no source for new rosters | Null |
| Wider ranges when starters are unnamed | A small effect | Kept |

## Not tried yet

- **Separate starters from the bullpen** with Retrosheet play-by-play files.
- **Mark down pitchers with no earlier starts.** In 2005-2014 their teams won about 3 points less often than the model expected.
- **Stretch ratings for star pitchers,** to fix the bias above.
