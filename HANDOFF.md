# Handoff

Where the project stands and why, for whoever picks it up next. [AGENTS.md](AGENTS.md) covers setup and rules. Update this file whenever something here stops being true.

**Last updated:** 2027-01-02

## Where things stand

**Works today:** win probability for the NFL, college football, the NBA, the NHL, college basketball, MLB, and tennis singles, a tested range around every probability, ratings that update each morning in season, reproducible tests, an MCP server that runs hosted or locally, and a static website in `public/`.

**Not built:** accounts.

## How the code fits together

```
data source -> <league>/data.py -> ratings -> daily.yml -> ratings branch -> predictor.py -> server.py -> agent
                                                       \-> record branch
```

| File | Job |
|---|---|
| `nocap/mlb/data.py` | Downloads, checks, and reads game logs |
| `nocap/mlb/ratings.py` | Moves team and pitcher ratings forward in time. Leaks would start here |
| `nocap/mlb/models.py` | Lists the models and fits them |
| `nocap/mlb/backtest.py` | Tests and scores them |
| `nocap/mlb/uncertainty.py` | Measures and tests the range around each probability |
| `nocap/mlb/daily.py` | Keeps the published ratings current from final scores |
| `nocap/mlb/predictor.py` | Predicts one game |
| `nocap/balldontlie.py` | Downloads NBA, NHL, and MLB scores |
| `nocap/engine/` | What every league with daily ratings shares: ratings with their uncertainty, predictions, testing, and the live record |
| `nocap/cbb/`, `nocap/cfb/`, `nocap/nba/`, `nocap/nfl/`, `nocap/nhl/` | One league each: `data.py` gets its games, `models.py` holds its settings and card text, `predictor.py` its team names |
| `nocap/tennis/`, `scripts/tennis.py` | Tennis: its own player ratings, testing, and predictions. It shares the live record, archive, and daily job |
| `nocap/stats.py`, `scoring.py`, `catalog.py` | Shared by every sport: probability math, test scores, and model files |
| `.github/workflows/daily.yml` | Each morning in season, for each league: rebuilds the ratings, updates the `ratings` branch, and adds to the `record` branch |
| `scripts/record.py` | Saves predictions before games and scores them after |
| `scripts/injury_list.py` | Fetches and saves the private list of NBA players who are out |
| `scripts/contributed.py` | Runs the contributed models, in a job that cannot change anything |
| `scripts/get_branch.sh` | Copies the `ratings` or `record` branch, and fails if GitHub cannot be reached, because an empty copy would erase the other leagues |
| `nocap/cbb/community/`, `scripts/test_model.py` | Contributed college models, one file each, and the command that tests them |
| `nocap/server.py` | MCP tools, a thin layer over each `predictor.py`. Used locally and hosted |
| `nocap/feedback.py`, `nocap/usage.py`, `supabase/migrations/` | Send an agent's feedback, count tool calls, and define the tables that store both |
| `.github/workflows/health.yml`, `scripts/health.py` | Each day, fail if the ratings, the live record, or the archive is missing something |
| `.github/workflows/server.yml`, `scripts/check_server.py` | Each hour, fail if the live server does not answer. [AWS starts it](docs/pregame.md#the-aws-setup) |
| `scripts/check_timer.py` | Fail if AWS has stopped starting those checks. It runs on GitHub's own schedule |
| `infra/alerts.yml` | AWS alarms for when AWS cannot start our workflows, and a monthly spending limit. [Who is told](docs/pregame.md#if-the-timers-stop) |
| `infra/watch.yml` | Checks the server, Supabase, and the daily data from AWS each hour, apart from GitHub. [What watches what](docs/monitoring.md) |
| `infra/daily.yml` | One email each morning that says [how everything is](docs/monitoring.md#the-daily-email) |
| `.github/workflows/keep-database.yml` | Calls the database twice a week, because free Supabase projects pause when quiet |
| `api/index.py`, `vercel.json` | Serve those tools at `/mcp` |
| `server.json` | The listing in the public MCP registry |
| `scripts/own_data.py` | Runs our models on someone else's CSV file of games |
| `scripts/archive.py` | Keeps a private copy of every file the models have read, and brings any day's copy back |
| `.github/workflows/archive.yml` | Run by hand: archives what the daily job does not download, then restores everything as a check |
| `.github/workflows/backup.yml`, `scripts/backup.py` | Four times a day, copies the archive, the database, the code, the record, and the ratings to AWS. [Backups](docs/backups.md) |
| `.github/workflows/drill.yml`, `scripts/drill.py` | Each week, rebuilds everything from that copy alone, and repeats past predictions |
| `scripts/tune.py` | Chooses rating settings on 2005-2014 only |
| `scripts/backtest.py` | Runs the test and writes `nocap/models/` |
| `scripts/league.py` | Tests a football or basketball league, and writes its daily ratings |
| `scripts/odds.py` | Compares each league's model with betting odds |
| `scripts/ranges.py` | Measures how wide each league's ranges should be |
| `experiments/league_ranges.py`, `mlb_ranges.py` | Count how often ranges hold the truth, on invented leagues |
| `experiments/` | The log of every idea tried for each sport, and `run.py`, which reruns the football and basketball ones |

## Decisions and why

- **Baseball settings were chosen on 2005-2014, and tests start in 2015.** The final configuration was then scored on 2015-2026. A first attempt crashed while building the calibration table, before showing any score.
- **The baseball default is `mlb-runs-starters`, not the ensemble.** The ensemble was no better, and the simpler model is easier to explain.
- **Results are held until the date has passed.** Both games of a doubleheader see the same ratings, and a suspended game counts only from the day after it finishes.
- **Doubtful requests are refused or flagged.** A name that fits two pitchers is an error, not a guess. Games more than one season past the ratings are refused.
- **Baseball learns from final scores during a season, not box scores.** Box scores every day would score 0.6769, against 0.6777, but we have no free source that we may use. The published scores assume final scores only, as the live model does.
- **Baseball ranges widen in August,** when ratings are more wrong about teams. We chose the date by looking at the test seasons too, so the published check is slightly flattering.
- **Uncertainty is measured with ratings frozen.** Ratings that update after each game correct themselves, which hides how wrong they were.
- **Weights are plain JSON,** so loading a model cannot run hidden code.
- **The hosted server keeps no questions,** only [daily totals](#usage-and-health).
- **Signups and feedback go to one Supabase table,** from the website's two forms and the `send_feedback` tool. A page row with no `goal` is an update signup. An email on a feedback row was given for a reply only, so do not send it updates.
- **`public/card.png` is the preview shown when someone shares a link.** Redo it if the headline or the leagues change.
- **The page's look:** forest green (`#1f4d36`), one typeface (Archivo, hosted in `public/fonts`), mowed-grass stripes, and the probability range as the only graphic. The homepage chart shows real upcoming games. Each morning the college job picks them (`nocap/cbb/chart.py`) and saves `homepage.json` on the `ratings` branch, which the page loads. The page keeps a backup copy, refreshed with `scripts/homepage_chart.py --embed`. Soonest games get first pick of the curve, bold lines are the games the live record scores next, and hypothetical matchups only fill gaps. Hayden asked for green, minimal, and agent-focused.
- **The headline says prediction models, and the next line says sports first.** That matches the registry listing and leaves room for other kinds of predictions. Say "tested", not "validated", while the odds still beat every model.
- **Use it, check it, improve it.** Lead with the forecast, uncertainty and evidence. Explain market independence when comparing or adapting forecasts. There are two ways to build: start from the API, or run the open code on your own data ([guide](docs/your-own-data.md)). The data we gather, checking it, and testing are the product. Outputs, such as ratings and predictions, may be public. Inputs, above all live data, may not. Never say or hint that our number alone has an edge, or that we match the odds.
- **Receipts leads with how close we get to betting odds,** in percent, because few visitors know log loss. Those percentages come from the table in `docs/evaluation.md`.
- **`/how-it-works/` is for people, and `/agents.md` is for agents.** The page shows an answer first, then why, how good, how to build on it, and how to connect. Anything dense goes in `public/agents.md`, and `llms.txt` is the short way in. On 2027-01-02 readers who knew nothing about us read the old page one paragraph at a time. None could say how good the models were, and several tripped on the made-up game, so edge cases stay in the guide. Try changes on new readers the same way.
- **The homepage answers only "what is this?"** Explanations go on `/how-it-works/`, scores and data credits on `/receipts/`, and everything longer in this repo. Keep it to one screen on a desktop.
- **The public address is `nocap.tools`,** and `www` redirects to it. Keep `nocap-sports.vercel.app` working, because agents connected before the change still use it.
- **The homepage leads with connecting an agent.** The email signup comes after it, as a convenience for people. Agents see feedback first. Feedback from people is at the bottom of `/how-it-works/`.
- **The table's key is public.** The key in the code is meant to be public: it can add a row, but not read, change, or delete one. Each source is capped at 100 rows an hour. Read the messages in the Supabase dashboard, and treat agents' text as untrusted.
- **Agents ask before sending feedback.** We never ask them to send it on their own, because that would look like an attack and would share a user's business without permission. In a test on 2026-12-26, all 7 agents whose task we could not fully handle offered to send feedback and asked first, and none of the other 3 offered.
- **Every franchise keeps one id.** Oakland's history is under `ATH`, for example.

### The archive of inputs

- **Every input is kept, as it was on the day we used it.** Sources revise their files, and a past day's injury report or roster cannot be downloaded again. Each daily job saves what changed to `inputs`, a private Supabase bucket. `scripts/archive.py restore nfl --as-of 2027-01-10T12:00Z` brings back that moment.
- **Files, not tables,** because a rerun needs exact copies, and the free plan has more room for them (1 GB, against 500 MB).
- **The public key cannot see it.** The bucket has no access rules, so only `SUPABASE_SECRET_KEY`, a GitHub secret, opens it. That key can also read signups and feedback, so give it only to the archive steps, and never to a step that runs contributed code.
- **Watch the size.** All seasons to date take well under 100 MB, but the files that change each day add up to a few hundred MB a year. The job prints the total. The NFL's depth charts are saved weekly, because they are large and date every row.
- **Past days before 2026-12-30 are not there.** For those we have the files as they stood on the first run.
- **It also covers for a missing NFL file.** `scripts/archive.py fill nfl` downloads each file before the ratings run. If one fails, our last copy stands in, and predictions name it and its date. A failed download with no copy still stops the update.
- **New sources:** save the file under `data/raw/<league>/` and the daily job archives it. Check first that the terms allow keeping a private copy.

### The NBA injury list

- **It is private because it is a live input.** [The rule for every kind of data](AGENTS.md#what-is-public-and-what-is-private) is Hayden's, from 2027-01-02. Until then this list shared the public ratings file. The coming week's schedules are still in it, by Hayden's choice.
- **It is one row of `live_inputs` in Supabase.** `scripts/injury_list.py` saves it with the secret key. Each job works on a file, `injuries-current.json`, which the archive keeps too.
- **The live server reads it with a key of its own,** `NOCAP_LIVE_KEY` on Vercel. That key can read this table one row at a time and do nothing else. The database keeps only its hash, in `private.live_key`. To change it, add the new hash, change Vercel, redeploy, and delete the old hash.
- **Without the key or the list, predictions still work.** They say that they do not know who is out, and agents can pass `home_out` and `away_out`. So does anyone's own copy of this code.
- **Any new live input goes the same way,** not on the `ratings` branch.

### Noticing old data

- **A source can keep answering and stop adding results.** The job then succeeds on old data. So each ratings file counts games that should be over and have no result (`missing_results`), and the NFL's also lists inputs that are behind (`old_inputs`). Predictions warn about both.
- **Only games after the last known result count,** because a single old game without a score is common and harmless.
- **The daily job fails at its last step when either is true.** The ratings are already out by then. The failure is only there so that GitHub tells us.

### Usage and health

- **Usage is kept as daily totals,** in `private.usage` in Supabase, so there is nothing personal to protect and nothing to clean up. The public key can only add one to a total. Anyone could inflate them with it, so treat a sudden jump with care.
- **To read them,** run this in the Supabase SQL editor:
  ```sql
  select tool, outcome, game, own_news, sport, question, sum(calls) as calls
  from private.usage where day > current_date - 30
  group by 1, 2, 3, 4, 5, 6 order by calls desc;
  ```
- **Demand for what we lack is the `sport` and `question` columns,** from agents that look it up with `list_models`. Most questions we cannot answer never reach us, because agents read what we cover and stop. So compare sports with each other, and do not read the totals as all the demand. Requests with an option we do not have are not counted.
- **A count is saved after the agent has its answer** (`AfterResponse` in `nocap/usage.py`), and before the request ends, so that Vercel keeps the server running until it is done. Saving first had added about a third of a second to each call. The count gives up after a second and is never sent again, because one that timed out may have been saved. A crash can lose a count, which is fine for this. Only the live server counts.
- **Health has no table.** GitHub keeps each job's result and log, which name the source that answered, where sources disagree, and the credits left at The Odds API. Two checks cover what those cannot: hourly, a live server that is down, and daily, a job that never ran or that finished and left something out. They run on GitHub too, so they cannot notice GitHub itself stopping.
- **The daily check scores the live record again from the archive's files** (`scripts/health.py`). If the totals differ from the daily job's, the archive lacks that day's files or the record is wrong. It asks no data source.
- **It also fails if** an upcoming game has no new prediction from every model we run, a prediction has an impossible number, a game of the last two days finished with no prediction that counts, a predicted game has no result after 36 hours, the NBA injury list in use is not in the archive, or the archive passes 800 MB. Each problem shows for two or three days, then ages out, so read the first alert. Tennis misses some matches by design, so there only a total loss counts.
- **Missing ratings are a problem only in `PLAYING` months** (`scripts/health.py`). Around opening day, there may be no schedule yet. If a season starts a month or more late, as baseball's might in 2027, the check will fail daily until it does.

### Registry listing

- **`server.json` is the listing.** Descriptions are capped at 100 characters, so the longer pitch lives in the server's instructions, the README, and `llms.txt`.
- **The name leaves out sports on purpose,** because other kinds of predictions are planned. A name cannot be changed once published, only replaced by a new listing.
- **Say what works today.** Models beyond sports are plans, and our models trail betting odds, so the listing says "backtested" and claims no more.
- **`public/.well-known/mcp-registry-auth` proves we own `nocap.tools`.** It holds a public key. The private key is not kept anywhere lasting, so for each publish, make a new pair, replace this file, merge, and run `mcp-publisher login http --domain nocap.tools` then `mcp-publisher publish`. The [registry's guide](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/authentication.mdx) has the commands.
- **A published version cannot be edited.** To change the listing, raise the version in `nocap/__init__.py` and `server.json` together, then publish again.

### Adding a league

Add `nocap/<league>/` with the same three files, a row in `daily.yml`, a tool in `server.py`, and an experiment log. `data.py` must return games in the columns that `nocap/engine/schedule.py` lists. The rest is shared. If the data says something about players, turn it into points in `home_news` and `away_news`, as `nocap/nfl/players.py` does.

- **Predictions start before the first game.** Until a season has a result, `scripts/league.py` carries last season's ratings through one summer and publishes them. `results_through` keeps its real date, and `uncertain_from` holds the first game's, so the summer is not counted twice. If no game has a date yet, nothing is published.
- **A final needs two real scores.** `decided` in `nocap/engine/schedule.py` picks the games that count, for ratings and the live record alike, and turns their scores into numbers. Use its columns, not the source's. The rest wait, with a warning in the log.
- **The live record checks the teams, not only the game's id.** It compares team ids, or names for rows saved before 2027-01-02.

### NFL

- **One number per team carries the news.** `nocap/nfl/players.py` turns the quarterback and missing regulars into points. The ratings learn from each result with those points taken out, so they measure the team without its quarterback.
- **Missing regulars were null in practice and clear in the final check.** We kept them on the final check. See [the log](experiments/nfl.md), and judge them by the live record.
- **The live model has to guess the starter.** It takes the top quarterback on the depth chart who is not ruled out. A user can name another.
- **`nfl-team-ratings` runs only as a comparison,** so the live record shows what the news is worth.
- **Nothing is cached between runs,** only archived. The data is open and downloads in a minute or two. If a file fails, [our copy stands in](#the-archive-of-inputs).
- **The reserve list is each team's own latest.** A team has no roster in its week off, so one latest week for the whole league would lose its list.
- **Final injury reports come out two days before most games.** Until then, `missing_inputs` says so and only the reserve list counts. The report covers one game: for later ones, predictions use `later` in the ratings file, which leaves it out.

### College football

- **The model knows only final scores,** with the NFL's approach and its own settings. Each team starts a season partway to its conference's average. Independents stand alone (`load` in `nocap/cfb/data.py`).
- **A season is named for the year it starts,** as in the NFL, so January's playoff is in the same file as September. `NAMED_FOR_START` in `nocap/catalog.py` decides this for every league.
- **Bowls and playoffs are its weak spot.** It barely beat the baseline on the 134 unseen ones ([log](experiments/cfb.md#the-final-check)). Fix this before August 2027 if you can.
- **It shares a key and 1,000 free calls a month with college basketball.** Two calls a day here, and seven there. If one runs out, both stop.
- **Past seasons come from our archive, not a cache** (`fill_cfb` in `scripts/archive.py`). The source refuses long bursts of calls. The current season always comes fresh, and so does last season each August, in case our copy was saved before the final.
- **There is no backup source.** If it fails, or sends only part of a season (`check_complete`), the job fails, the last ratings stay, and predictions warn after 40 hours.
- **The daily job runs from August to January.** In 2026-27 the final is on January 25.

### Tennis

- **Two leagues, `atp` and `wta`, one package.** They share code in `nocap/tennis/` and a folder in the archive, and nothing else: separate ratings, settings, files, and record.
- **It does not use the shared team engine.** Hundreds of players come and go, and each needs a level on every surface, so each player has a small block of uncertainty of their own. The published file holds those blocks, and the server does the math without pandas.
- **Nobody is at home.** Code shared with other leagues still says `home` for the first player listed. Swapping players must swap the answer, so the model has no constant.
- **The probability is for a completed match.** Retirements and walkovers are left out everywhere, and every reply says so.
- **Each day's update asks for 20 days back and 9 ahead** (`refresh` in `nocap/tennis/data.py`), one call for each tour, and replaces what we had for those days. Files hold one month, so that the archive stays small. Past seasons come from the archive.
- **SportsDataHQ and AcesAPI are one source with two doors.** If neither answers, our copy stands in, predictions say so, and the daily job fails at its end.
- **The live record misses matches by design.** A next round is known only the evening before, and the job runs once a day, so some matches start before we can predict them. They count as missed, and `missed_because` in `summary.json` says why.
- **Nobody tells us when play began.** Each update compares the source's list with our last copy. If a listed start had passed, `earlier_start` keeps it, and only predictions from before it count (`earlier_start` in `nocap/tennis/data.py`). The same players in the same round of an event are the same match, even under a new id. Our archive keeps every day's list.
- **Tennis rates players on the universal date,** in the tool and the record (`ZONE` in `nocap/tennis/predictor.py`). Other leagues use New York's.
- **Ranges do not use the fitted weights.** See `chance` in `nocap/tennis/predictor.py` and [docs/tennis-ranges.md](docs/tennis-ranges.md).
- **Draws list placeholders such as "TBD".** `read` drops them.
- **The tour season opens in the last days of December,** under the next year's number (`current_season` in `nocap/catalog.py`).
- **A second forecast is saved privately each day,** to compare from 2027-12-01 on. Do not change `nocap/tennis/challenger.py`, or look at scores before then. If the published model gets a new version, the comparison has to start again. [The rules](docs/tennis-challenger.md).
- **Most useful next:** Challenger and ITF results, which need another source.

### NBA

- **Fitted on five seasons, not ten,** because home advantage has been shrinking.
- **The first run needs over an hour.** The free data plan allows five requests a minute. After that, past seasons come from an encrypted cache and a run takes a few minutes.
- **The morning job reads the injury list** (`nocap/nba/injuries.py`) from the paid BALLDONTLIE plan, and saves which regulars are out [for the live server](#the-nba-injury-list). `players.json` holds what each is worth. Names an agent passes in `home_out` or `away_out` replace our list. Only "out" and "doubtful" count. A star who may not play gets a warning.
- **Two backups stand in if BALLDONTLIE's list fails,** as it will when the paid plan ends: DunkAPI, then Realtime Sports API. **They are not second opinions.** On 2026-12-31 Realtime Sports API had the same return date for all 116 players it shared with BALLDONTLIE and the same notes for 114, and DunkAPI nearly the same statuses. So all three probably copy one source, and an error there reaches all of them. DunkAPI carries no notes, so it misses a few players ruled out while listed as day-to-day. If all three fail, predictions say they do not know who is out, and the daily job fails at its end to tell us.
- **The live record runs both versions:** 0.2.0 with the injury list and 0.1.0 without. Compare them on the same games. It is the first fair test, because past injury lists are not in our plan.
- **NBA games are predicted again about 20 minutes before they start,** once the AWS timer is set up. See [docs/pregame.md](docs/pregame.md).
- **An absence stops counting after 10 games,** because the team's rating has adjusted by then.
- **Refresh what players are worth about once a month,** while we have a paid NBA plan: run the "NBA player worth" workflow, and commit the file it prints. If the plan lapses, the file still works, but yearly stats give about two thirds of the gain. `BALLDONTLIE_PER_MINUTE` sets the plan's rate. Player stats since 1980 are in the archive.
- **`missing_inputs` always lists injuries and lineups** for every league but the NFL, because agents pass that field on.
- **Neutral sites are not in the data.** `nocap/nba/data.py` corrects only the ones we are sure of.

### NHL

- **Ratings learn from a blend of goals and shots on goal,** because a hockey score is mostly luck. `learned` in `nocap/nhl/data.py` makes it, as a `learn` column that the shared engine uses instead of the margin. Everything is in goals, so ratings are published with four decimals.
- **Three sources feed it** (`refresh` in `nocap/nhl/data.py`). BALLDONTLIE, a paid plan, comes first. Puck API, which is free, fills in results and shots that it is missing, and replaces it if it does not answer. The Odds API adds bare final scores if neither has a result. If the first two both fail, our archived schedule stands in.
- **The paid plan can lapse.** On 2027-01-01 Puck API had the same 1,344 games, start times, and arenas this season. All 649 final scores matched, and shots differed by one for one team in 12 games. Predictions carry no warning when Puck API takes over. Games keep their ids, so the live record still scores them. Two cautions: both may copy the league's own feed, so an error there reaches both, and Puck API promises no uptime.
- **Without shots, ratings learn from goals alone,** which cost about 2.6 thousandths of log loss when we hid shots from January on. Predictions say so once that lasts over 36 hours, and the daily job then fails at its end to tell us.
- **A tied or missing final score is not a result.** The NHL has no ties, so `read_schedule` leaves such a game open until a backup has a real score. This rule is the NHL's alone.
- **The warning about shots is for outages.** It stops once a later game has shots, even if an old one never gets them.
- **If the archive is down, the sources are still asked,** and that day's Odds API scores go in a file of their own (`backup-scores-<time>.json`), so they never replace the full list. Every such file is read.
- **Puck API's box scores and injury reports go to the archive** for later ideas: `2027-puck-boxes-*` holds what each run fetched, and `2027-puck-injuries-*` each day's report.
- **To practice a failure,** run "League test" with `no-balldontlie` or `no-shots`. To use The Odds API in another league, add it to `SPORTS` and call `backup.fill` in its `read_schedule`.
- **Starting goalies are left out on purpose.** In a private test, knowing both did not measurably help ([log](experiments/nhl.md)).
- **Settings were first chosen on another source,** then checked again on this one. The log has the details.
- **Neutral sites are guessed** from arenas that host three games or fewer all season.
- **The archive holds box scores, players, and standings too,** which no model uses yet. Those came from BALLDONTLIE, 2001 to 2026-12-31.
- **"League test" runs any NBA or NHL test on the archive,** for when you have no data key. With `test`, it prints the model files as text to copy back.

### College basketball

- **Our two models share one code path.** They differ only in `Settings` (`nocap/cbb/models.py`). The tool serves `cbb-roster-ratings`. `cbb-team-ratings` runs only so the live record can compare them.
- **2024-2026 has been scored once for the new model,** so it is no longer unseen. The live record is the next clean test.
- **Failed ideas stay out of the main code.** They live in `experiments/run.py`, and the log says what each one did.
- **Ratings live on their own branch.** A push to `main` redeploys the site, and daily commits would bury the history. The server downloads the file and keeps it for an hour.
- **The model stores uncertainty for every pair of teams,** not one number per team. This fit past margins better, and it is what makes the range depend on the matchup.
- **Two names are always enough.** The daily ratings file carries the coming week's schedule, so a prediction needs no second lookup. If the teams have no game listed, the answer is for a made-up game today, and the first warning says so. A time the schedule contradicts is corrected or flagged, never passed over.
- **Every start is turned into Eastern time first.** Tired legs, dates, and ids depend on the day, so without this one game gave two answers. `updated_at` in the same file tells a quiet week from a missed update.
- **The live record looks two days ahead.** Scheduled jobs can start hours late: the first one ran six hours after its set time. The last prediction saved before a game counts.
- **The `record` branch is never force-pushed.** Its history is the proof that predictions came first.
- **A new model joins the record as a file in `nocap/cbb/community/`,** with a card written by `scripts/test_model.py`. Every model is scored on the same games, and the page warns that with many models one will look best by luck.
- **Read contributed code before merging it.** It runs every day, in a job of its own (`contributed` in `daily.yml`) that cannot write to this repo and never holds the Supabase key. It passes on only a file of numbers, which `scripts/record.py` checks, and it cannot speak for our own models. The code can still read that job's raw college data, and a determined author might find its data key. Rerun the final test yourself, because outside pull requests cannot use the key.
- **`nocap/models/status.json` decides which models run and which one answers.** The rules are in [docs/model-status.md](docs/model-status.md). Next reviews: 2027-02-01, and after the season.
- **A daily run rebuilds everything from 2005.** It takes a few minutes, and a missed or corrected day fixes itself.

### Betting odds

- **Odds do not show how wide a range should be.** They share much of our error about teams, so most of them land inside a correct range. `scripts/ranges.py` measures the error itself, from games alone. Run it before changing any range, and choose on practice seasons. [How it works](docs/uncertainty.md#how-we-check-the-ranges).
- **Ranges were also checked on invented leagues,** where the truth is known ([results](docs/team-ranges.md)). The fitted weight is fine here, unlike in tennis. College ranges use the normal curve, because college results follow it (`NORMAL_RANGES` in `nocap/engine/model.py`). Their probabilities still use the logistic one.
- **The win total check was wrong until 2027-01-02.** It counted our doubt about each single game twice, so right ranges seemed to hold 85%, not 80%. That had led us to narrow college football's ranges by mistake. The NHL's were narrowed by the same check, but its seasons are long enough for the error to matter little.
- **College football's bowl range is set by date** (`BOWL_DOUBT` in `nocap/cfb/models.py`), and changes no probability.
- **Odds are a yardstick, never an input.** `scripts/odds.py` compares every league with them. Rerun it when a primary model changes, and update the table in `docs/evaluation.md` and on the Receipts page.

## Traps

- **The hosted server has no pandas.** It gets only the `dependencies` in `pyproject.toml`, so nothing that `nocap/server.py` imports may load pandas at the top. From 2026-12-31 to the fix on 2027-01-01, one such import kept it from starting, and every call failed. A test now checks this.
- **Raw basketball and baseball data must not leave the job.** Others can read the logs, caches, and artifacts of a public repo, so the job prints only totals and encrypts its cache. College football's stay in the job and our private archive. The NFL's data is open.
- **GitHub pauses scheduled jobs after 60 days without repo activity.** Check the daily job each September, and run it by hand once.
- **The 2027 MLB season may start late.** Owners locked out the players on 2026-12-02. Opening Day was set for late March. The baseball job runs from March to October, and starts publishing once the source lists that year's schedule. It listed no 2027 games on 2026-12-28. Until then, predictions use the files in this repo.
- **Every test season is now used up, in every sport.** Choosing new ideas by those scores will make results look better than they are. The live record is the next clean test.
- **`--check` allows a difference of 0.0002,** because math libraries differ slightly between machines.
- **Claude's apps share addresses.** Hosted calls from many people can come from the same IP address, so a tight per-address limit would block everyone.

## Every winter

Baseball learns from final scores during a season, and from box scores once it is over. Each December or January:

1. Move `COMMIT` and `SEASONS` in `nocap/mlb/data.py` to a copy of Retrosheet with the new season, and add its hash to `data/retrosheet-manifest.json`. Extend `TEST_SEASONS` in `scripts/backtest.py`.
2. Run `python scripts/backtest.py`, then update the scores in the docs and on the site. A test fails until they match.

If this is skipped, the baseball job stops with an error in March, and 2028 predictions do not work.

## Next steps, in order

1. **Being found.** Agents that tried the server used it well, but one from outside Anthropic said it would never have found it alone. No Cap has been in the public MCP registry since 2026-12-29 (see [Registry listing](#registry-listing)). Next, check whether the directories that copy from it have picked it up, and submit it to the ones that have not.
2. **Better models.** The best untried ideas are at the end of each [experiment log](experiments/). For college, start with box scores. For the NBA, rate whole lineups ([log](experiments/nba.md#who-is-playing)), which needs box scores every day. Questions from the 2027-01-01 review that need data first:
   - **College:** keep dated rosters, because a past season's list can show who became eligible later. Compare the two models on early-season games.
   - **NBA:** count late runs and lineup coverage before reading anything into version 0.2.0 against 0.1.0. The published test score does not include live injuries.
   - **NFL:** score the actual starter, last week's, and a dated depth chart on the same games. The test knows who started.
   - **Baseball:** the live record never names starters, so compare it with 0.6789, the score without them, not 0.6777. Archive probable starters before testing them.
3. **A second question type,** such as runs scored, to try the `count` format on a real model.
