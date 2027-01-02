# Predicting NBA games again just before they start

Each morning's job predicts the next two days. Teams name late absences and starters after that, so we predict again about 20 minutes before each game.

```
AWS timer, every 15 minutes -> GitHub workflow "NBA pregame" -> scripts/pregame.py
                                  -> one more file on the record branch, if a game starts in 18 to 33 minutes
                                  -> the new list of who is out, on the ratings branch
```

- **Why AWS:** GitHub's own timer started our daily job about eight hours late. AWS only presses the button. The work stays on GitHub, with the keys it already has.
- **What counts:** the live record scores the last prediction saved at least 15 minutes before the start, so nothing else had to change. Each prediction is saved with the time the run finished asking its sources. If that leaves a game less than 15 minutes, its earlier prediction counts, and the new injury list still goes out.
- **Who is out:** the injury list, corrected by the day's lineups. Inactive players are out, and confirmed starters play. Some teams' starters come too late for us: on 2026-12-31, half were first listed 15 minutes before the start or later.
- **What is kept:** the archive gets every list a run downloaded, and `injuries-used.json` names the one that counted.
- **If something fails:** with no lineups it uses the injury list, and with no injury list it keeps this morning's. If the timer stops, the morning prediction counts, as before. The daily health check fails if half or more of a day's games were missed. If a list cannot be archived, the run fails, after everything public is out.
- **Limits:** a run with no game about to start makes one request. Otherwise it also uses two DunkAPI credits, about 300 of the 500 free ones a month. When the paid BALLDONTLIE plan ends, each run will need four, which is over the limit.

## The AWS setup

1. **[infra/nocap-access.yml](../infra/nocap-access.yml) is created by an administrator,** as the stack `nocap-access`. It lets one IAM user manage resources named `nocap-*` and nothing else, and it holds the GitHub token. That user cannot read the token, send it anywhere but our workflow, change its own limits, or make a role that goes past them.
2. **[infra/pregame-timer.yml](../infra/pregame-timer.yml) is created by that user,** as the stack `nocap-pregame`. It is the timer. It also starts the hourly check of the live server, with `server_only`, because this workflow is the only address that AWS may send to, and GitHub skips most of its own hourly runs.

The token is a [fine-grained GitHub token](https://github.com/settings/personal-access-tokens/new) for this repository only, with "Actions: Read and write". The token itself could start any workflow here. What limits it is the fixed address in `nocap-access`, and that nobody can read it back. When it expires, both timers stop working: update `nocap-access` with a new one. To stop both, delete `nocap-pregame`.

### After changing the timers

Each needs a run on `main` that AWS started (`workflow_dispatch`), not one started by hand:

1. Just after one minute past the hour, a run of `pregame.yml` titled "Server check": `server` passed, and `predict` was skipped.
2. At the next :08, :23, :38, or :53 in playing hours, a run titled "NBA pregame": `predict` passed, and `server` was skipped.
3. In CloudWatch, for the rules `nocap-server` and `nocap-pregame`, `Invocations` in `AWS/Events` rose and `FailedInvocations` did not. AWS shows no data for it until something fails.

### If the timers stop

**Who is told:** if the token expires or GitHub refuses a call, no job starts, so none can fail. `scripts/check_timer.py` covers that. It fails, and GitHub emails whoever last changed the schedule in `server.yml`, if AWS has started no passing server check for 130 minutes, which is two missed. It runs on GitHub's own schedule, which can be hours late (over 7 on 2027-01-02), so the warning can be too. A faster one needs an AWS alarm, which an administrator would have to allow.

1. Open the last "Server check" run. If it failed, the server is the problem, not the timer.
2. In CloudWatch, look at `FailedInvocations` for both rules. If `Invocations` stopped too, check that the rules are enabled.
3. Look at the connection: `aws events describe-connection --name nocap-pregame`. It should say `AUTHORIZED`. That does not prove that GitHub still takes the token.
4. If the token expired, an administrator updates `nocap-access` with a new one.
5. Check both timers again, as above.
