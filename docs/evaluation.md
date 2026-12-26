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
- **Ratings** come from the end of the season before, as in the published models. `if_updated_daily` in the results shows the score when ratings also use each finished game of the season.
- **Uncertainty** is tested on team win totals. See [uncertainty.md](uncertainty.md).
- **Margins of error** come from resampling whole dates 2,000 times.
- **Known optimism:** the test uses the pitchers who actually started, and announced starters sometimes change.

## College basketball win probability

- **Settings** were chosen on 2008-2015 with `scripts/tune_cbb.py`, which never loads later seasons. The test seasons were scored after that.
- **Testing** covers 2016-2026, named for the year each season ends. Before each season, the model is refitted on the 10 seasons before it.
- **Ratings** use every finished game from earlier days, as the published ratings do.
- **Uncertainty** is tested on team win totals and margins. See [uncertainty.md](uncertainty.md).
- **Known optimism:** rosters come from today's records, which may list players who joined or left mid-season. Without rosters at all, log loss is 0.5294 instead of 0.5280, so this can matter only a little.

## Live record

Test results can flatter a model, because people keep adjusting it after seeing them. So each morning in season we also save predictions for the next two days of college games, then score them once the games are over. The [record](https://github.com/hburgoyne/nocap-sports/tree/record) states its rules and lists every saved prediction.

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
