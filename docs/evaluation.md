# How models are tested

These rules apply to every accuracy number published here.

## Rules

1. **Test forward in time.** Train on earlier games, test on later ones. Never shuffle games across seasons.
2. **No future information.** A prediction may use only what was known at its `as_of` time. Season totals that include later games do not qualify.
3. **Always show a baseline.** For win probability, the first baseline is the historical home win rate. The second is a simple team rating.
4. **Report the sample size.** Small differences over a few hundred games are often luck, so give a confidence interval with any claim that one model beats another.
5. **Keep a forward record.** Once a model is live, its predictions are saved before each game and scored after it. Nothing is removed from that record.

## MLB win probability

- **Settings** were chosen on 2005-2014 with `scripts/tune.py`, which never loads later seasons.
- **Testing** covers 2015-2026. Before each season, every model is refitted on the 10 seasons before it.
- **Ratings** work as the published ones do. Team ratings move with every final score from earlier days. Box scores, which also rate pitchers, count only once a season is over.
- **Starting pitchers** are often not named yet. `if_starters_unnamed` shows the score without them.
- **Uncertainty** is tested on team win totals by month. See [uncertainty.md](uncertainty.md).
- **Margins of error** come from resampling whole dates 2,000 times.
- **Known optimism:** the test uses the pitchers who actually started, and announced starters sometimes change.

## College basketball win probability

- **Settings for `cbb-roster-ratings`** were chosen on 2010-2023 with `experiments/run.py`, which never loads later seasons. So its scores on 2016-2023 are flattering. The clean test is 2024-2026, scored once: `unseen_seasons` in the results.
- **Settings for `cbb-team-ratings`** were chosen on 2008-2015, before any later season was scored.
- **Testing** covers 2016-2026, named for the year each season ends. Before each season, the model is refitted on the 10 seasons before it.
- **Ratings** use every finished game from earlier days, as the published ratings do.
- **Uncertainty** is tested on team win totals and margins. See [uncertainty.md](uncertainty.md).
- **Known optimism:** past rosters show some hindsight. Since 2022, about 95% of listed transfers played that season, so a roster partly reveals who stayed healthy and eligible. This could flatter November most, where the new model gains 5.8 thousandths over the old one. It gains 1.9 to 2.4 from December to February. The live record has no such hindsight.

## NBA win probability

The method is the same as for college basketball, with these differences:

- **Settings** were chosen on 2008-2022. The clean test is 2023-2026, scored once.
- **Weights and the baseline** look back five seasons, not ten.
- **One correction after the final check:** the test of ranges held teams fixed on the day the range was set, though our published ranges widen as a game gets further away. We fixed the test for both leagues. It changed no prediction. The NBA's result ten weeks into a season went from 72% to 77%. A second fix, on 2027-01-02, stopped the test from counting part of our doubt twice, which brought it to 74%.
- **These scores are without players.** Rosters, injuries, and trades are not used, so there is no hindsight about them.
- **Knowing who is out helps.** The live model reads each morning's injury list. With every missing regular named, log loss on 2023-2026 fell by 0.0067 (0.0038 to 0.0094), and the model got 85% of the way to betting odds, not 77%. That is a best case: it used who actually missed each game, and up-to-date player stats. See [the log](../experiments/nba.md#telling-the-model-who-is-out).

## NFL win probability

The method is the same as for college basketball, with these differences:

- **Seasons** are named for the year they start. Settings were chosen on 2010-2021. The clean test is 2022-2026, scored once.
- **News about players** uses only what came before each game: injury reports, reserve lists, and earlier games. Almost no player it counts as out went on to play that week.
- **Known optimism:** the test uses the quarterback who really started. When we guessed starters from depth charts for 2025 and 2026, we were right about 96% of the time.
- **Part of the gain needs care.** On the unseen seasons, news about players took log loss from 0.6323 to 0.6202. The quarterback alone took it to 0.6252. The rest, about 40%, comes from other missing regulars, which showed no gain in practice and which we kept after seeing this test.
- **Ties** are left out.

## College football win probability

The method is the same as for college basketball, with these differences:

- **Seasons** are named for the year they start, so January's playoff games belong to the year before. Settings were chosen on 2010-2022. The clean test is 2023-2025, scored once.
- **Only games between two FBS teams count,** with each season's own members.
- **These scores are without players,** so there is no hindsight about them.
- **Bowls and playoffs are much harder for it.** On the 134 unseen ones, log loss was 0.6805 against 0.6895 for the baseline. The interval on that gain runs from -0.059 to +0.078.
- **Neutral sites** are as the source marks them. It marks none in most regular seasons before 2008.

## NHL win probability

The method is the same as for college basketball, with these differences:

- **Settings** were chosen on 2014-2022. The clean test is 2023-2026, scored once for the finished settings. We had already scored those seasons with the same settings on another source, and got the same result.
- **Weights and the baseline** look back four seasons.
- **Ratings learn from goals and shots on goal.** The test still asks only who won, overtime and shootouts included.
- **These scores are without players or goalies,** so there is no hindsight about them.
- **Neutral sites** are guessed from arenas that host three games or fewer in a season, using the whole schedule.

## Tennis win probability

The method is the same as for college basketball, with these differences:

- **Each tour has its own model.** Settings were chosen on 2011-2022. The clean test is 2023-2026, scored once.
- **The baseline is a coin flip,** because nobody is at home. Elo from wins is the more serious comparison, and the models beat it on the practice seasons ([log](../experiments/tennis.md#every-idea-against-the-current-model)).
- **Only completed main-draw matches are scored.** Retirements, defaults, and walkovers, about 4% of matches, neither teach the ratings nor count in the test. So a probability means "if the match is completed".
- **Results are held until the next day,** in universal time. A few matches are misdated, and we move those to the latest date that fits the draw.
- **The live record wants a prediction an hour before the start,** not 15 minutes, because tennis starts move. A match with no known start never counts. Once a listed start has passed, we assume that play began, so nothing saved after a suspension counts, even if the match is listed again for the next day.

## Compared with betting odds

No model uses odds. They are an outside yardstick, and a hard one: they reflect everything the public knows by the start of the game. Lower log loss is better, and each row uses the same games throughout.

| Games | Home win rate | Our model | Odds | How much better the odds are, with a 95% interval | Our share of the way from the home rate to the odds |
|---|---|---|---|---|---|
| College basketball, 2024-2026 (15,592) | 0.6603 | 0.5387 | 0.5350 | 0.004 (0.001 to 0.006) | 97% |
| NFL, 2022-2026 (1,373) | 0.6886 | 0.6202 | 0.6072 | 0.013 (0.005 to 0.021) | 84% |
| College football, 2023-2025 (2,342) | 0.6808 | 0.5484 | 0.5337 | 0.015 (0.007 to 0.023) | 90% |
| NBA, 2023-2026 (4,670) | 0.6873 | 0.6171 | 0.5959 | 0.021 (0.015 to 0.027) | 77% |
| Women's tennis, Grand Slams 2025-2026 (965) | 0.6931 | 0.5369 | 0.5294 | 0.007 (-0.001 to 0.015) | 95% |
| Men's tennis, Grand Slams 2025-2026 (953) | 0.6931 | 0.5586 | 0.5270 | 0.032 (0.020 to 0.043) | 81% |
| NHL, 2026-27 to date (133) | 0.6850 | 0.6593 | 0.6486 | 0.011 (-0.002 to 0.022) | 71% |
| MLB, 2026 (1,884) | 0.6908 | 0.6816 | 0.6770 | 0.005 (0.001 to 0.009) | 66% |

- **If you have closing odds, they are the better single number.** Ours is free and open, comes with a range and its reasons, and answers "what if?"
- **Averaging with the odds did not help.** A plain average was worse than the odds in the NBA (by 0.006), and gave no clear gain anywhere. When the weights were fitted on earlier seasons, the blend beat raw odds in college by 0.0015. Correcting the odds alone, without our model, gave about half of that. What our model added, 0.0008 (0.0000 to 0.0018), is too close to zero to claim.
- **Box scores would help baseball most.** With pitchers and teams updated from them every day, the same model scores 0.6790 on these games, which is 85% of the way. We have no free source of them that we may use. Daily final scores, which we do use, gained almost nothing in 2026, though they helped clearly over 2015-2026.
- **The NHL row is a first look.** 133 games are too few to say how far behind the odds we are, and its interval includes no difference. They are a fifth of the season so far: the ones our only openly licensed source covers.
- **Tennis is measured from a coin flip,** not a home rate, so its share is not comparable with the others. It covers only the last eight Grand Slams, where odds are sharpest and men play best of five.
- **Seasons** are the ones we never used to choose settings. Baseball has only 2026, because that is what the source covers.
- **College odds may be softer than the best market.** On 937 games from 2024-25 that a second source also covers, its odds scored 0.5215, against 0.5262 for these and 0.5250 for our model. The differences could be chance. About 10% of games, mostly mismatches, have no listed odds.

Rerun it with `python scripts/odds.py nfl`, or `atp`, `cbb`, `cfb`, `nba`, `nhl`, `mlb`, or `wta`. It prints totals only. The bookmaker's margin is removed by scaling both prices to add up to 100%.

## Experiments

Every idea goes in a log, whether or not it helped: [college basketball](../experiments/cbb.md), [NBA](../experiments/nba.md), [NFL](../experiments/nfl.md), [college football](../experiments/cfb.md), [NHL](../experiments/nhl.md), [tennis](../experiments/tennis.md), and [baseball](../experiments/mlb.md). A failed idea that nobody wrote down gets tried again.

## Live record

Test results can flatter a model, because people keep adjusting it after seeing them. So each morning in season we also save predictions for the next two days of games, then score them once the games are over. The [record](https://github.com/hburgoyne/nocap-sports/tree/record) states its rules and lists every saved prediction.

- **The main measure is log loss,** beside the baseline's on the same games.
- **A changed model gets a new version number** and its own row. Older versions keep their scores.
- **Results appear as totals only.** The data's terms do not clearly allow a public list of every game's winner.
- **Small samples mislead.** One season can show whether a model beats the baseline, but probably not which of two similar models is better.

## Scores

| Score | What it tells you | Better |
|---|---|---|
| Log loss | How good the probabilities are, with heavy penalties for confident mistakes | Lower |
| Brier score | Average squared error of the probabilities | Lower |
| Calibration | Whether things given a 60% chance happen about 60% of the time | Closer to the stated probability |

Log loss is the main score. Accuracy, meaning how often the likelier side won, can be listed but never on its own, because it ignores how confident the model was.

## Count predictions

For stats such as runs or strikeouts, a model gives a probability for each possible count. These are scored with the ranked probability score, which gives partial credit for being close.
