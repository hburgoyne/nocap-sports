# Tennis follow-up after PR 38

Claude, start from current main on a new implementation branch. Read AGENTS.md, HANDOFF.md, [the experiment log](../experiments/tennis.md) and [range diagnostics](tennis-ranges.md). Keep the published ATP and WTA forecasts, ranges, model selection and public record unchanged. Keep this work tennis-specific.

## First deliverable — collect evidence before matches start

1. Verify the first production daily run for each tour. Trace a forecast from the archived schedule through ratings, tool response, saved probability and interval, restore and settlement against an official completed result. Record UTC timestamps, model version, evidence and missed-match reasons. Distinguish the one-hour schedule cutoff from verified first play. If evidence is unavailable, mark the check pending and give the exact next check. Never backfill prospective predictions.
2. Run the combined layoff and head-to-head experiment from experiments/tennis.py alongside production in the daily job. Reuse its definitions and freeze the parameters before collection. Snapshot both forecasts privately from identical inputs at the same time. Include tour, stable match and player IDs, schedule revision, forecast time, data cutoff, model versions, probability and range. Reuse existing archive and restore paths. No extra provider calls should be necessary.
3. Make retries idempotent and preserve prior snapshots. Report shadow failures and missing pairs without interrupting public forecasts. Apply the same eligibility, suspension, substitution and completed-match rules to both sides. Compare the latest jointly eligible pair per match. Never combine forecasts from different cutoffs.
4. Before seeing results, document the first review date or sample target, minimum useful improvement and decision rule per tour. Report paired log loss as primary, Brier score and calibration as checks, tournament-clustered uncertainty, matched counts and missingness. Separate main draws and qualifying. Require a later review before changing production.

Ship collection independently if the research takes longer. The prior combined log loss gains of 0.00103 ATP and 0.00061 WTA came from development seasons. Use 2011–22 for development, label 2023–26 as already examined and reserve new forecasts for prospective evaluation.

## Investigate range accuracy

- **Returns after more than 60 days.** Simulated coverage fell to 71–74%. Compare current drift with extra variance that decays over the first few completed matches back. Separate off-season gaps, missing histories and genuine observed absences where possible. Never infer injury from a gap. Track the candidate range alongside the unchanged production probability to isolate its effect. Measure the cost in extra width and propose warning text for uncertain returns.
- **Grass.** Later-season margin ratios were 0.58 ATP and 0.81 WTA. Check transfer from overall ability, surface history and calendar effects. Repeat with cross-tournament pairs, report pair counts and uncertainty, and compare hard and clay before proposing narrower ranges.
- **Extreme performances.** Simulated heavy tails gave 70% ATP and 69% WTA coverage. Compare empirical standardized residual quantiles and tail frequencies by tour, surface and format against simulations of the full rating process. Residuals include rating error. Check plausible alternative performance distributions before changing the logistic assumption.

Run experiments/tennis_ranges.py with multiple reproducible seeds and scripts/ranges.py for both tours. Report simulated true-probability coverage, lower and upper misses, and typical width by subgroup. On real matches report margin and cross-tournament win shared-error ratios with intervals. Those ratios cannot establish 80% coverage. Preserve period boundaries and count rematches once.

## Implementation PR checklist

- Test player reversal, no future inputs, 60/61-day boundaries, decay, UTC rollover, stale feeds, duplicate runs, changed opponents, suspensions, cutoff enforcement, archive restoration and shadow failure isolation.
- Demonstrate unchanged production output on identical fixtures. Run pytest and applicable repository checks. Log experiments, including null results, commands, before/after tables and limitations. Keep provider data and credentials private.
- Include collection status, first eligible forecast time per tour, verification still pending and how to disable shadow collection without losing history. Do not wait for a full prospective sample to open the implementation PR.
