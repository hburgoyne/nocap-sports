# What watches No Cap

Two systems watch, so that neither can hide its own silence. GitHub checks deeply, once a day. AWS checks simply, each hour, and holds no password for any of it.

| What could go wrong | Who notices | After | Who is told |
|---|---|---|---|
| nocap.tools does not answer | AWS, `nocap-watch-server` | two failed hourly checks | critical |
| Supabase's database or storage does not answer | AWS, `nocap-watch-supabase` | two failed hourly checks | critical |
| Half or more of the NBA games that began in the last three hours were not predicted again | AWS, `nocap-watch-pregame` | two failed half-hourly checks | critical |
| A league in season has old ratings, no live record for them, or no new predictions. Or no daily health check passed in 36 hours | AWS, `nocap-watch-data` | three failed hourly checks | warning |
| No complete [backup](backups.md) in 24 hours | AWS, `nocap-watch-backup` | two failed hourly checks | warning |
| AWS cannot start our workflows | AWS, [infra/alerts.yml](../infra/alerts.yml) | minutes, or two hours of silence | [pregame.md](pregame.md#if-the-timers-stop) |
| We spend half, or all, of the month's limit, or are on course to ($5, for resources tagged `project=nocap`) | AWS, the budget `nocap-monthly` | up to a day | warning |
| The daily email could not be sent | AWS, `nocap-daily-failed` | an hour | warning |
| The record or the archive has gaps | GitHub, `scripts/health.py` | a day | GitHub's email |
| The server does not answer, or AWS has gone quiet | GitHub, `server.yml` | hours, because GitHub skips runs | GitHub's email |

"Critical" and "warning" are the topics `nocap-critical` and `nocap-warning`. Each alarm sends one message when it starts and one when it ends.

## How the AWS checks work

[infra/watch.yml](../infra/watch.yml), stack `nocap-watch`, holds one small function, its timers, and the alarms. Each check that passes adds one to the metric `Passed` in the namespace `NoCap`. An alarm goes off when nothing was added for too long, so it also notices if the function or its timer stops.

- **Create it in two steps,** or every alarm goes off at once, as on 2027-01-02. Create the stack with `SendAlerts` false, start each of the five checks once, and when the alarms say `OK`, update it with true.
- **Nothing it does counts as use or is saved.** It lists the server's tools without using one. It asks Supabase for two things that are refused: a count with an empty name, which the table's own rule rejects, and a file the public key cannot see. Being refused that way shows that both are working.
- **Leagues rest.** A league is checked only in the months when it plays all month, as in `scripts/health.py`. Tests keep the two lists equal.
- **If GitHub is down,** the server and Supabase checks go on. The pregame and data checks read GitHub's branches, so they fail, rightly: no prediction can be saved then.
- **A lone postponed game** can look like a missed one if nothing else began near it.

## The daily email

At 15:03 UTC, [infra/daily.yml](../infra/daily.yml), stack `nocap-daily`, sends one email to the topic `nocap-daily`: the state of every alarm, the last backup, this month's spending, and each league's live record. Its subject says whether anything needs a look. An alarm that is missing counts as one going off.

- **A problem that lasts** sends one alert, then shows in each daily email until it ends. We do not open GitHub issues for it: this repository is public, and they would only repeat the email.
- **Spending** counts only what carries the tag `project=nocap`, so give every stack that tag. The budget is in `infra/alerts.yml`. The tag must also be turned on once, in the AWS billing console under Cost allocation tags. AWS lists a new tag there about a day after its first use.
- **New alarms** go in the list `ALARMS` in that file. A test fails if one is left out.

## When an alert comes

1. Read the log group `/aws/lambda/nocap-watch` in CloudWatch (us-east-1). Each check prints what was wrong.
2. **Server:** look at the runtime logs on Vercel. A merge that changed what the server imports is the usual cause.
3. **Supabase:** open the project's page. A free project that nobody uses for a week is paused, and one click brings it back.
4. **Pregame:** follow [If the timers stop](pregame.md#if-the-timers-stop).
5. **Backup:** look at the last "Backup" run on GitHub.
6. **Data:** look at the last "Daily ratings" and "Health check" runs on GitHub.
