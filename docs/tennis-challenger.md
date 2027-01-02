# The private tennis challenger

Each day we save a second tennis forecast beside the published one, to see on new matches whether it is better. It changes nothing that we publish.

**These rules were written on 2027-01-02, before any result.** Do not change them, or any number in `nocap/tennis/challenger.py`, while we collect. A changed model gets a new version and starts again.

## What we save

| Name | What it is |
|---|---|
| `atp-player-ratings`, `wta-player-ratings` 0.1.0 | The published forecast, worked out again from the same inputs |
| `atp-breaks-and-meetings`, `wta-breaks-and-meetings` 0.1.0 | **The challenger.** The same ratings, plus two things: whether a player is back from over 60 days without a match, and past meetings. It is `layoff-and-meetings` in [the log](../experiments/tennis.md) |
| `atp-wider-after-breaks`, `wta-wider-after-breaks` 0.1.0 | The published probability with a wider range for six matches after a break. It tests the range alone ([why](tennis-ranges.md#after-a-long-break)) |

- **Weights are fixed,** fitted like the published ones on main-draw matches of 2022-2026. A break lowers a player's chance by about 7 points in an even match for the men, and 5 for the women.
- **All forecasts in a run share one moment and one set of inputs.** Each row holds the match and player ids, the listed start, when the source last changed the listing, when the ratings were made, and the last result they used.
- **Each run is one new file,** `tennis-challenger/<tour>-<time>.csv` in our [private archive](../HANDOFF.md#the-archive-of-inputs). Nothing is ever replaced, and the file's name holds its hash. A retry adds a copy, which does no harm.
- **It makes no calls to the data source.**

## Which matches count

The public record's rules decide (`settle` in `nocap/engine/record.py`): completed matches only, the same two players, and saved at least an hour before the earliest time that play may have begun. On top of that:

- Both forecasts must come from the same run. We use the last such run in time, and never join two runs.
- A match without both is counted as unpaired, never filled in later.

## How we will judge it

Each tour is judged alone, on main-draw matches. Qualifying is reported apart and decides nothing.

- **Reviews:** 2027-12-01, 2028-12-01, and 2029-12-01. The report refuses to show scores before the first.
- **Main measure:** how much lower the challenger's log loss is on the same matches, with a 95% interval from redrawing whole tournaments.
- **Smallest gain worth having:** 0.5 thousandths of log loss.

| At a review | Then |
|---|---|
| At least 1,000 pairs, a gain of 0.5 or more, and an interval above zero | Propose it as the published model, in a pull request of its own |
| The interval is all below 0.5 | Stop. It is not worth the code |
| Neither | Keep collecting. Stop at the third review |

Brier score, and how often favorites win against what we said, are checks. If either is clearly worse, look into it before proposing. The wider range cannot be judged this way, because nobody sees a true chance. It will be judged on the same pairs of matches as [the other ranges](tennis-ranges.md).

**An answer will take years, and may not come.** The gain in practice was small, and single matches are mostly luck:

| | Gain in practice | Main-draw matches a season | Margin of error after one season | After three | Chance that three seasons show it, if the gain is real |
|---|---|---|---|---|---|
| Men | 1.03 | about 2,600 | ±1.87 | ±1.08 | about 45% |
| Women | 0.61 | about 3,800 | ±1.65 | ±0.95 | about 25% |

Gains and margins are in thousandths of log loss. These assume that we catch every match. We will miss some, so expect a little worse. Collecting costs nothing, which is why it is still worth doing.

## Commands

```bash
python scripts/challenger.py save atp ratings/   # what the daily job runs
python scripts/challenger.py try atp ratings/    # the same, without saving
python scripts/challenger.py report atp          # what we have so far, and the scores from the first review on
python experiments/tennis.py atp freeze          # where the weights came from
python experiments/tennis.py atp power           # where the table above came from
```

"League test" with `challenger` runs `report` and `try` on our archive.

**If it fails,** everything public is already out. The daily job then fails at its end, so that GitHub tells us.

**To stop it,** set the repository variable `TENNIS_CHALLENGER` to `off`. What we have stays in the archive.

## The first live forecasts

Checked on 2027-01-02, in universal time. Both tours' first daily run was [this one](https://github.com/hburgoyne/nocap-sports/actions/runs/53243445111).

| Step | Men: Dedura v Faria, match 187778 | Women: Krueger v Birrell, match 187963 |
|---|---|---|
| Schedule downloaded | 03:49:32 | 03:50:17 |
| Ratings made | 03:49:33, results through 2026-12-13 | 03:50:18, through 2026-12-20 |
| Schedule archived | 03:49:37 | 03:50:22 |
| Public forecast saved | 03:49:40: 0.20258 (0.09042 to 0.39366) | 03:50:25: 0.60250 (0.38591 to 0.78522) |
| The tool's code on the published ratings | The same | The same |
| Listed start | 2027-01-03 04:00 | 2027-01-03 02:00 |
| Result and scoring | **Pending** | **Pending** |

- **The listed start is not proof of when play began.** The source never says ([more](../HANDOFF.md#tennis)).
- **Still to check:** after the daily run of 2027-01-04, `atp/summary.json` and `wta/summary.json` on the `record` branch should show these two as scored, or say why not. Compare each winner with the tournament's own site.
- **Missed so far:** none. No listed match had finished.
- **The challenger's first forecasts** come with the first daily run after this is merged. A try on our archive made them for all six matches then in range.
