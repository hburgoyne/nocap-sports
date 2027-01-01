# Model review after NHL

Reviewed main at `f7c8d10`. This branch contains findings and synthetic reproductions for NBA, MLB, NFL and men's Division I basketball. Production behavior is unchanged. After PR #28 merges, bring main into this branch and check which shared issues remain. Coordinate shared score validation with the NHL changes.

## Reproduce

Run from the repository root with the development dependencies installed.

```sh
python -m pytest -q
python -m pytest -q reviews/post-nhl/regressions.py
```

The standard suite passed 208 tests at the review commit. Each of the five [opt-in tests](regressions.py) fails on that commit. They document possible failure modes. This review did not establish how often they occur in production or repeat private backtests. Move each case into the corresponding normal test module as its fix lands. Keep a positive control for valid inputs.

## Fix first

1. **NBA cutoff integrity** — `scripts/pregame.py` captures the clock before refreshing injuries and lineups. A run beginning 18 minutes before tipoff and taking four minutes still records 18 minutes of lead time. Capture the actual completion time, recheck the 15-minute cutoff per game and preserve the earlier eligible prediction when a refresh is late. Keep retrieval time distinct from save time. Test both late and timely runs.
2. **MLB incomplete finals** — `nocap/mlb/daily.py::current` accepts a missing score when comparing NaN to a number. The synthetic Boston run rating moved from 0.34089 to 0.37040 without a valid final. Require two finite nonnegative integer scores and a valid league outcome before updating ratings, advancing results_through or settling predictions. Flag incomplete finals for recovery. Preserve legitimate shutouts and handle NFL ties separately.
3. **Shared settlement** — `nocap/engine/record.py::settle` joins on game ID alone. A Duke–Virginia forecast can score against Duke–Syracuse under the same ID. Validate the unordered participant pair before selecting the last eligible forecast. Prefer stable IDs, support historical rows with normalized names, allow genuine home/away reversals and count unresolved mismatches as missed.

## Next fixes

4. **Opening games** — `scripts/league.py::publish_ratings` returns before the first current-season final because `nocap/engine/backtest.py::rate` advances seasons only on finished games. Initialize the new season once from previous ratings, current conferences and available roster information. Keep the real prior results date and avoid adding offseason drift twice. Verify CBB, NBA and NFL opening slates and the transition after the first final.
5. **NFL reserve lists** — `nocap/nfl/players.py::today` uses one league-wide latest roster week. When team B publishes week 3 first, team A loses its week 2 reserve list. Select each team's latest applicable roster, flag stale information and distinguish a complete roster with no reserves from a missing roster.
6. **NBA archival coverage** — code inspection only. In `.github/workflows/pregame.yml`, backup injuries saved as `injuries-dunkapi.json` or `injuries-realtime-sports.json` can miss the archive step when lineups fail. Archive the inputs actually used and verify an as-of restore for each fallback provider.

## Evaluate separately

- **CBB** — preserve dated preseason and in-season roster snapshots. Compare early-season results with the older cbb-team-ratings model. Historical rosters can reveal later eligibility.
- **NBA** — continue paired injury-adjusted and plain forecasts. Measure deadline misses and lineup coverage before interpreting changes in log loss. The published historical score excludes live injury adjustments.
- **NFL** — compare actual starters, last week's starters and timestamped depth-chart forecasts on identical games. The historical test knows who started.
- **MLB** — the automatic record omits starters. Use the unnamed-pitcher historical reference (0.6789 log loss) alongside the actual-starter result (0.6777). Archive probable starters and scratches before testing a new variant. Track in-season pitcher updates separately.

Keep the historical record intact. Report any confirmed impacts separately. Storage redundancy and additional feed subscriptions are independent follow-up decisions.
