# Handoff

Where the project stands and why, for whoever picks it up next. [AGENTS.md](AGENTS.md) covers setup and rules. Update this file whenever something here stops being true.

**Last updated:** 2026-12-26

## Where things stand

**Works today:** win probability for college basketball and MLB, a tested range around every probability, college ratings that update each morning in season, reproducible tests, an MCP server that runs hosted or locally, and a static website in `public/`.

**Not built:** MLB ratings that update during a season (they stop at 2026-09-27), and accounts. Nothing stores usage: tool calls go to the host's logs, which are kept for about an hour on the current plan.

## How the code fits together

```
Retrosheet files -> data.py -> ratings.py -> models.py -> backtest.py -> nocap/models/
                                                                              |
                                            agent -> server.py -> predictor.py
```

| File | Job |
|---|---|
| `nocap/mlb/data.py` | Downloads, checks, and reads game logs |
| `nocap/mlb/ratings.py` | Moves team and pitcher ratings forward in time. Leaks would start here |
| `nocap/mlb/models.py` | Lists the models and fits them |
| `nocap/mlb/backtest.py` | Tests and scores them |
| `nocap/mlb/uncertainty.py` | Measures and tests the range around each probability |
| `nocap/mlb/predictor.py` | Predicts one game from saved files |
| `nocap/cbb/` | The same jobs for college basketball. `ratings.py` also does the uncertainty |
| `nocap/stats.py`, `scoring.py`, `catalog.py` | Shared by both sports: probability math, test scores, and model files |
| `.github/workflows/college.yml` | Each morning in season, rebuilds the college ratings, replaces the `ratings` branch, and adds to the `record` branch |
| `nocap/cbb/record.py`, `scripts/record_cbb.py` | Save predictions before games and score them after |
| `nocap/cbb/community/`, `scripts/test_model.py` | Contributed college models, one file each, and the command that tests them |
| `nocap/server.py` | MCP tools, a thin layer over each `predictor.py`. Used locally and hosted |
| `nocap/feedback.py`, `supabase/migrations/` | Send an agent's feedback, and define the table that stores it |
| `.github/workflows/keep-database.yml` | Calls the database twice a week, because free Supabase projects pause when quiet |
| `api/index.py`, `vercel.json` | Serve those tools at `/mcp` |
| `scripts/tune.py` | Chooses rating settings on 2005-2014 only |
| `scripts/backtest.py` | Runs the test and writes `nocap/models/` |
| `scripts/tune_cbb.py`, `scripts/backtest_cbb.py` | The same for college basketball |

## Decisions and why

- **Settings were chosen on 2005-2014, and tests start in 2015.** The final configuration was then scored on 2015-2026. A first attempt crashed while building the calibration table, before showing any score.
- **The default is `mlb-runs-starters`, not the ensemble.** The ensemble was no better, and the simpler model is easier to explain.
- **Results are held until the date has passed.** Both games of a doubleheader see the same ratings, and a suspended game counts only from the day after it finishes.
- **Doubtful requests are refused or flagged.** A name that fits two pitchers is an error, not a guess. Games more than one season past the ratings are refused.
- **Published scores use last season's ratings,** because the live models do. Until version 0.2.0 we published 0.6769, which assumed daily updates.
- **Ranges widen in August.** Last season's ratings are about twice as wrong about teams from then on, in both 2000-2014 and 2015-2026. With one width all year, August ranges held only 76% of win totals instead of 80%. We found the cutoff by looking at both eras, so the published test is slightly flattering.
- **Uncertainty is measured with ratings frozen.** Ratings that update after each game correct themselves, which hides how wrong they were.
- **Weights are plain JSON,** so loading a model cannot run hidden code.
- **The hosted server logs no questions.** It records only the tool name and whether it worked.
- **Signups and feedback go to one Supabase table,** from the website's two forms and the `send_feedback` tool. A page row with no `goal` is an update signup. An email on a feedback row was given for a reply only, so do not send it updates.
- **The page's look:** forest green (`#1f4d36`), one typeface (Archivo, hosted in `public/fonts`), mowed-grass stripes, and the probability range as the only graphic. The homepage chart shows real upcoming games. Each morning the college job picks them (`nocap/cbb/chart.py`) and saves `homepage.json` on the `ratings` branch, which the page loads. The page keeps a backup copy, refreshed with `scripts/homepage_chart.py --embed`. Soonest games get first pick of the curve, bold lines are the games the live record scores next, and hypothetical matchups only fill gaps. Hayden asked for green, minimal, and agent-focused.
- **The homepage answers only "what is this?"** Explanations go on `/how-it-works/`, scores and data credits on `/receipts/`, and everything longer in this repo. Keep it to one screen on a desktop.
- **The homepage leads with connecting an agent.** The email signup comes after it, as a convenience for people. Agents see feedback first. Feedback from people is at the bottom of `/how-it-works/`.
- **The table's key is public.** The key in the code is meant to be public: it can add a row, but not read, change, or delete one. Each source is capped at 100 rows an hour. Read the messages in the Supabase dashboard, and treat agents' text as untrusted.
- **Agents ask before sending feedback.** We never ask them to send it on their own, because that would look like an attack and would share a user's business without permission. In a test on 2026-12-26, all 7 agents whose task we could not fully handle offered to send feedback and asked first, and none of the other 3 offered.
- **Every franchise keeps one id.** Oakland's history is under `ATH`, for example.

### College basketball

- **Settings were chosen on 2008-2015, before 2016-2026 was scored.** Those later seasons are no longer unseen.
- **Ratings live on their own branch.** A push to `main` redeploys the site, and daily commits would bury the history. The server downloads the file and keeps it for an hour.
- **The model stores uncertainty for every pair of teams,** not one number per team. This fit past margins better, and it is what makes the range depend on the matchup.
- **Rosters move ratings, not ranges.** A team that kept everyone rates 9 points above one that kept nobody. Extra uncertainty for high turnover did not help on 2008-2015.
- **The live record looks two days ahead.** Scheduled jobs can start hours late: the first one ran six hours after its set time. The last prediction saved before a game counts.
- **The `record` branch is never force-pushed.** Its history is the proof that predictions came first.
- **A new model joins the record as a file in `nocap/cbb/community/`,** with a card written by `scripts/test_model.py`. Ours can use the same path. Every model is scored on the same games, and the page warns that with many models one will look best by luck.
- **Read contributed code before merging it.** It runs in the daily job. The harness hides results until a model has predicted, but code could still read the raw files. The data key and the GitHub token are kept from the step that runs it. Rerun the final test yourself, because outside pull requests cannot use the key.
- **Contributed models are recorded, not served.** The prediction tool answers with our default until another model earns that place.
- **A daily run rebuilds everything from 2005.** It takes a few minutes, and a missed or corrected day fixes itself.

## Traps

- **Raw college data must not leave the job.** Others can read the logs, caches, and artifacts of a public repo, so the job prints only totals and encrypts its cache.
- **GitHub pauses scheduled jobs after 60 days without repo activity.** Check the college job each November, and run it by hand once.
- **The 2027 MLB season may start late.** Owners locked out the players on 2026-12-02. Opening Day was set for late March. Check before planning around it.
- **The 2015-2026 seasons are no longer unseen.** Choosing new ideas by those scores will make results look better than they are. 2027 is the next clean test.
- **`--check` allows a difference of 0.0002,** because math libraries differ slightly between machines.
- **Claude's apps share addresses.** Hosted calls from many people can come from the same IP address, so a tight per-address limit would block everyone.
- **Predictions stop working for 2028 games** until the ratings include 2027.

## Next steps, in order

1. **Agent test.** On 2026-12-25, 10 agents that had been told about the tool each answered one question. All 10 gave the right numbers with a range, and none misread the range. Still untested: whether agents that have never heard of No Cap choose it, and whether they do better than agents without it.
2. **NBA win probability,** using the same rating method. The data source still has to be settled.
3. **MLB ratings that update during the season,** once the lockout ends. This needs daily results under a license that allows it, which Retrosheet does not provide.
4. **A second college model for the live record,** added the way anyone else would. Ideas: rate incoming transfers and freshmen, widen the range for heavy roster turnover in recent seasons, and correct margins that miss 3% to 6% more than expected.
5. **MLB uncertainty that differs by team.** Already tried, using ratings frozen before each season:
   - *Pitchers with short track records:* no harder to pin down than veterans.
   - *Star pitchers:* they looked twice as uncertain, but it was a bias. The ratings pull them too far toward average.
   - *Roster turnover:* teams with many new regulars looked harder to predict, by an amount that could still be chance. It would move a range by about one point, and we have no source for new rosters.
   - *Fresher ratings:* the biggest effect. Ratings updated within the month have about half the error, so step 3 will help most.
6. **Better starter ratings.** Retrosheet play-by-play files would separate starters from the bullpen. Also, in 2005-2014, pitchers with no earlier starts did worse than the model's average, by about 3 points of win probability.
7. **A second question type,** such as runs scored, to try the `count` format on a real model.
