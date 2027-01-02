# Predicting NBA games again just before they start

Each morning's job predicts the next two days. Teams name late absences and starters after that, so we predict again about 20 minutes before each game.

```
AWS timer, every 15 minutes -> GitHub workflow "NBA pregame" -> scripts/pregame.py
                                  -> one more file on the record branch, if a game starts in 18 to 33 minutes
                                  -> the new list of who is out, saved privately for the live server
```

- **Why AWS:** GitHub's own timer started our daily job about eight hours late. AWS only presses the button. The work stays on GitHub, with the keys it already has.
- **What counts:** the live record scores the last prediction saved at least 15 minutes before the start, so nothing else had to change. Each prediction is saved with the time the run finished asking its sources. If that leaves a game less than 15 minutes, its earlier prediction counts, and the live server still gets the new injury list.
- **Who is out:** the injury list, corrected by the day's lineups. Inactive players are out, and confirmed starters play. Some teams' starters come too late for us: on 2026-12-31, half were first listed 15 minutes before the start or later.
- **Who can see the list:** only the live server and our jobs. It is an input, so it is not on a public branch ([how it is kept](../HANDOFF.md#the-nba-injury-list)). A prediction still names who is out of its two teams.
- **What is kept:** the archive gets every list a run downloaded, and `injuries-used.json` names the one that counted.
- **If something fails:** with no lineups it uses the injury list, and with no injury list it keeps this morning's. If the timer stops, the morning prediction counts, as before. The daily health check fails if half or more of a day's games were missed. If a list cannot be archived, the run fails, after everything public is out.
- **Limits:** a run with no game about to start makes one request. Otherwise it also uses two DunkAPI credits, about 300 of the 500 free ones a month. When the paid BALLDONTLIE plan ends, each run will need four, which is over the limit.

## The AWS setup

1. **[infra/nocap-access.yml](../infra/nocap-access.yml) is created by an administrator,** as the stack `nocap-access`. It lets one IAM user manage resources named `nocap-*` and nothing else, and it holds the GitHub token. That user cannot read the token, send it anywhere but our workflow, change its own limits, or make a role that goes past them.
2. **[infra/pregame-timer.yml](../infra/pregame-timer.yml) is created by that user,** as the stack `nocap-pregame`. It is the timer. It also starts the hourly check of the live server, with `server_only`, because this workflow is the only address that AWS may send to, and GitHub skips most of its own hourly runs.

The token is a [fine-grained GitHub token](https://github.com/settings/personal-access-tokens/new) for this repository only, with "Actions: Read and write". The token itself could start any workflow here. What limits it is the fixed address in `nocap-access`, and that nobody can read it back. When it expires, both timers stop working: update `nocap-access` with a new one. To stop both, delete `nocap-pregame`.

### Updating `nocap-access`

Only an administrator can, so that the user it limits cannot give itself more:

1. In the AWS console, open CloudFormation in us-east-1, then the stack `nocap-access`, then **Update stack**, **Make a direct update**, and **Replace existing template**.
2. Upload [infra/nocap-access.yml](../infra/nocap-access.yml) from `main`.
3. Under **GitHubToken**, keep **Use existing value**, unless the token is what you came to change.
4. On the last page, tick the box that says the stack makes IAM resources with custom names, and submit. It should end at `UPDATE_COMPLETE`.

After that, create and update every other stack with the role `nocap-deploy` (`--role-arn`). CloudFormation sometimes refuses our user's own sign-in.

### After changing the timers

Each needs a run on `main` that AWS started (`workflow_dispatch`), not one started by hand:

1. Just after one minute past the hour, a run of `pregame.yml` titled "Server check": `server` passed, and `predict` was skipped.
2. At the next :08, :23, :38, or :53 in playing hours, a run titled "NBA pregame": `predict` passed, and `server` was skipped.
3. In CloudWatch (region us-east-1), for the rules `nocap-server` and `nocap-pregame`, `Invocations` in `AWS/Events` rose and `FailedInvocations` did not. AWS shows no data for it until something fails.

### If the timers stop

**Who is told.** If the token expires or GitHub refuses a call, no job starts, so none can fail. Two things notice:

- **AWS alarms,** within minutes ([infra/alerts.yml](../infra/alerts.yml), stack `nocap-alerts`). `nocap-pregame-failed` goes to the topic `nocap-critical`. `nocap-server-failed`, and `nocap-server-missing` after two silent hours, go to `nocap-warning`. Each sends one message when it starts and one when it ends. The hours with no games never set one off.
- **GitHub, as a fallback:** `scripts/check_timer.py` fails, and GitHub emails whoever last changed the schedule in `server.yml`, if no server check passed for 130 minutes. It runs on GitHub's own schedule, which can be hours late (over 7 on 2027-01-02).

**What a passing run does not prove.** A run started by hand looks the same as one from AWS, so a recent "Server check" does not show that AWS is well. And when AWS counts a start as successful, GitHub has only accepted the request.

1. Open the last "Server check" run. If it failed, the server is the problem, not the timer.
2. In CloudWatch, look at `FailedInvocations` for both rules. If `Invocations` stopped too, check that the rules are enabled.
3. Look at the connection: `aws events describe-connection --name nocap-pregame`. It should say `AUTHORIZED`. That does not prove that GitHub still takes the token.
4. If the token expired, an administrator updates `nocap-access` with a new one.
5. Check both timers again, as above.

### Who gets the AWS alerts

Addresses and phone numbers go on the topics by hand, never in this repo or a log.

- **Email:** subscribe each address to both topics. Each person must click the link AWS sends.
- **Text messages:** only for `nocap-critical`. A US number can get them only from a sender number that we rent and register with the carriers, and a new account can text only numbers it has verified. AWS caps spending on texts at $1 a month until we ask for more.
- **Test:** make an alarm named `nocap-test` that sends to one topic, set its state to `ALARM` and then `OK`, check that both messages arrived, and delete it.
