# Tennis singles implementation brief

Claude, start from the latest main on `feature/tennis`. Read AGENTS.md, HANDOFF.md, docs/model-status.md and docs/data-sources.md. Build pre-match winner probabilities for ATP and WTA main-draw singles. Start with whichever tour has verified coverage. Report results separately by tour.

**First milestone** — archive a real upcoming draw and its schedule, save a prediction before a verified start, and reconcile it against the official result. Use the Australian Open if timing and coverage permit. Keep the live record prospective even if that means starting at a later tournament.

## 1. Verify the feed before fitting a model

- Check [AcesAPI](https://acesapi.com/tennis-api) first. Review [usage rights](https://acesapi.com/docs/usage-rights), pricing and provenance. Confirm private retention, training, public forecasts, publication of fitted parameters and obligations after account closure. Document permissions in docs/data-sources.md before ingestion. Keep raw data and credentials private.
- Verify historical results **and** upcoming matches with stable player and match IDs, tour, draw, round, surface, best-of format, timestamps and result status. Measure pagination and monthly credits for history, daily refreshes and corrections. A results-only feed can support a backtest but cannot identify upcoming matches.
- Verify Challenger and ITF coverage separately. They are priorities for later research. Avoid mixing them into a tour-level model without measuring coverage and cross-tour performance. If access is missing, use synthetic fixtures and report the gap before purchasing data.

## 2. Establish a credible baseline

- Use separate rating pools per tour. Compare 50%, overall Elo and a blend of overall and surface Elo. Shrink sparse surface histories toward overall strength. Record every experiment in `experiments/tennis.md`. Start with hard, clay and grass. Define a fallback for unknown surfaces.
- Use rolling chronological evaluation. If coverage permits, tune through 2022 and reserve 2023–2026 for one locked evaluation. A result must have been known before the prediction. Where only dates exist, update after the day. Never infer order from draw position or use a tournament start date for every round.
- Report sample size, log loss, Brier score and calibration by tour, surface and match format. Show coverage and cold-start performance. Validate the uncertainty range separately. Defer injuries, live points, odds and complex features.

## 3. Handle tennis-specific outcomes and timing

- Score completed singles matches only for the first release. Exclude walkovers, retirements, defaults and cancellations from both training and scoring. Count exclusions by reason. Keep suspensions pending and settle resumed matches once, using the original start.
- Archive schedule changes and substitutions under `data/raw/tennis/`. Use UTC internally and preserve tournament-local dates. Test December events in the next tour season and matches crossing midnight.
- Tennis starts move with earlier matches. Distinguish confirmed times from “not before” estimates. Apply the existing 15-minute cutoff against verified first play. Without trustworthy start evidence, keep the prediction outside the scored record. Never use a resumed match as a fresh pre-match opportunity.

## 4. Integrate and verify

Add `predict_tennis_match(player_a, player_b, ...)` and connect the existing `tennis` discovery category. Use stable IDs, handle accents and reject ambiguous names. Swapping players must reverse the probabilities without introducing a home advantage. Reject changed opponents at settlement.

Reuse the private archive, model cards, daily workflow, health checks and record conventions. Use a tennis-specific adapter where team assumptions break. Keep the hosted server free of training dependencies. Verify restore, cutoff enforcement, duplicate results, late replacements and agreement between the tool and saved probabilities.

Run the full suite and tennis backtest. Open an implementation PR with source permissions, call budget, coverage, results, setup steps and unverified assumptions. Keep existing sports unchanged.
