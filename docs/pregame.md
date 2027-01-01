# Predicting NBA games again just before they start

Each morning's job predicts the next two days. Teams name late absences and starters after that, so we predict again about 20 minutes before each game.

```
AWS timer, every 15 minutes -> GitHub workflow "NBA pregame" -> scripts/pregame.py
                                  -> one more file on the record branch, if a game starts in 18 to 33 minutes
                                  -> the new list of who is out, on the ratings branch
```

- **Why AWS:** GitHub's own timer started our daily job about eight hours late. AWS only presses the button. The work stays on GitHub, with the keys it already has.
- **What counts:** the live record scores the last prediction saved at least 15 minutes before the start, so nothing else had to change.
- **Who is out:** the injury list, corrected by the day's lineups. Inactive players are out, and confirmed starters play. Some teams' starters come too late for us: on 2026-12-31, half were first listed 15 minutes before the start or later.
- **If something fails:** with no lineups it uses the injury list, and with no injury list it keeps this morning's. If the timer stops, the morning prediction counts, as before.
- **Limits:** a run with no game about to start makes one request. Otherwise it also uses two DunkAPI credits, about 300 of the 500 free ones a month. When the paid BALLDONTLIE plan ends, each run will need four, which is over the limit.

## Setting up the timer

[infra/pregame-timer.yml](../infra/pregame-timer.yml) describes everything on AWS: one timer, the address it calls, and a role that can do nothing else.

1. Make a [fine-grained GitHub token](https://github.com/settings/personal-access-tokens/new). Choose only this repository, and give it "Actions: Read and write" and nothing else. When it expires, the timer stops working.
2. In the [CloudFormation console](https://us-east-1.console.aws.amazon.com/cloudformation/home?region=us-east-1#/stacks/create), upload that file, name the stack `nocap-pregame`, and paste the token where it asks.

To stop it, delete the stack. To change the token, update the stack.
