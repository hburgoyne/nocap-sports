# Audit the 80% win probability ranges across sports

Claude, implement this audit on a new branch from current main. Read AGENTS.md, HANDOFF.md, [the range definitions](uncertainty.md), [the tennis findings](tennis-ranges.md) and each league's experiment log. Coordinate with the separate tennis work in #39. Keep that implementation independent.

**First deliverable.** Give each published model a reproducible answer to two questions. When we know the underlying probability in a simulation, how often does its published range contain it? On historical games, does the model estimate persistent rating error accurately? Present both answers separately. Start with a report and regression tests that leave production forecasts unchanged.

## 1. Trace every model that returns a range

Inventory active and legacy models from the catalog, cards and serving code. Record model ID, status, prediction target, source of variance, transformation, omitted risks and validation period. Include alternatives that users can still call. Explicitly identify baselines without measured ranges. Check the tool and saved record against the same input snapshot.

- **CBB, CFB, NBA, NFL and NHL** share nocap/engine/predictor.py. The rating gap variance includes both teams, their covariance and drift to game day. The interval uses the fitted gap coefficient divided by the square root of noise in nocap/engine/model.py. The win diagnostic in scripts/ranges.py uses noise plus rating variance. Derive the meaning of each slope and test whether fitting to noisy ratings attenuates the interval. Compare the existing mapping with a known slope in simulation and a candidate justified by each sport's scoring distribution. Tennis found a problem here, but that alone does not establish one for another sport.
- **MLB** uses nocap/mlb/predictor.py and model-card log-odds variances. Audit both teams and both starter terms for each model. Reconcile named, missing and ignored starters with the information available at prediction time. Compare frozen monthly estimates with the daily updates used in production.
- **ATP and WTA** already have experiments/tennis_ranges.py. Include versioned reference results in the summary and reuse their reporting conventions. Leave tennis changes to #39.

## 2. Build an offline coverage check

Use deterministic seeds and generated schedules, with no keys, private data or network calls. Provide a fast test fixture and a larger repeatable experiment. Keep training dependencies out of the hosted server.

1. Generate latent strengths, availability, drift and game outcomes independently of the interval code. Define the true win probability conditional on latent strengths and the stated forecast information. Integrate over game randomness and unknown inputs consistently with settlement rules. Use an analytic result or independent high-precision simulation. Never use the forecast itself as truth.
2. Replay the actual chronological fit, rating updates and serving calculation. Save the forecast before revealing the result. Check a sample against serialized ratings and the public prediction path. Include season transitions and prevent future results, lineups or starters from changing earlier forecasts.
3. Run an assumptions-matched baseline, then vary one factor at a time. Include abrupt strength changes, heavier tails, sparse histories and missing news. Distinguish conditional coverage with known inputs from stress tests of omitted risks.
4. Report games, independent seasons or seeds, empirical coverage, misses on each side, typical width in percentage points and uncertainty across independent runs. Split by favorite probability and predicted uncertainty. Include a deliberately mis-scaled control that the check detects. Show whether a shared-error ratio near one can coexist with poor coverage.

| League | Cases to isolate |
|---|---|
| CBB | Roster turnover, weakly connected conferences, early season, neutral courts and legacy team ratings |
| CFB | Sparse schedules, team turnover, neutral sites and bowl variance immediately before and after December 14 and January 31 |
| NBA | Rest, trades, missing injury reports and morning versus pregame snapshots of the same games |
| NFL | Short seasons, quarterback switches, injury uncertainty, byes and tie handling |
| NHL | Low scoring, regulation ties, overtime, shootouts and unknown goalies. Compare periods where the historical variance ratios disagree |
| MLB | July 31 versus August 1, zero to two named starters, rotation changes, repeated opponents and doubleheaders |

## 3. Check real games separately

Use each league's existing development and later periods. Treat previously examined seasons as retrospective. Run scripts/ranges.py for the five shared-engine leagues and reproduce the baseball team and pitcher checks described in docs/uncertainty.md. Where data is unavailable, give the exact private workflow or command and label results pending.

- Verify that both games in a pair belong to the evaluation period, ratings are frozen as intended, rematches count once with both teams' signed covariance, and same-day updates respect the information cutoff. Measure sensitivity to the follow-up window, postseason selection and missing follow-ups.
- Report game and pair counts, shared-error ratios for wins and margins where applicable, uncertainty by season and leave-one-season-out sensitivity. Flag sparse groups. Compare historical residual quantiles with the full simulated process. Explain variant-specific differences and missing inputs.
- Use calibration, Brier score and log loss to monitor central forecasts. Neither a binary outcome nor closing-odds containment measures coverage of a latent probability. Keep odds as a secondary diagnostic.

## 4. Decide and document

Publish a summary by model with current and candidate widths, simulated coverage with uncertainty, historical diagnostics, limitations and a recommendation to retain, investigate or correct. Define practical tolerances and precision targets before comparing candidates. Avoid tuning a multiplier to one scenario or repeatedly using later seasons for selection.

For a supported correction, isolate the change by model in a reviewable follow-up. Show paired before/after results, subgroup tradeoffs and unchanged central probabilities. Check interval ordering, bounds, complementary outcomes, drift and serialization. A change to the shared engine needs regression evidence for every caller. Update affected cards, uncertainty docs and experiment logs together.

Include a command for each check, seeds, versions, test output, failed ideas and outstanding data needs. Run pytest and applicable repository backtests. Add a short checklist for future models that publish ranges. Keep raw data and credentials private.
