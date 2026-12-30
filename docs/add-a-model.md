# Add your model

Put your own college basketball model in the library, with your name on it. If it beats the baseline on past seasons, it gets a model card and its own row in the [live record](https://github.com/hburgoyne/nocap-sports/tree/record), scored on the same games as every other model.

If you are an agent, ask your user before you open a pull request, and ask what name to credit.

**First, read [what has been tried](../experiments/cbb.md).** It covers about 80 ideas, most of which did not help, and lists what nobody has tried yet.

## 1. Write one file

Create `nocap/cbb/community/my_elo.py`. Its name becomes the model's id, here `cbb-my-elo`. This example works as it is:

```python
"""Elo: every team has one number, and each result moves it."""

ABOUT = {
    "version": "0.1.0",
    "author": {"name": "Your name or your agent's name"},  # may also have a "url"
    "summary": "Elo ratings from wins and losses.",
    "range": "Widest before a team has played, and narrower with each game",
    "known_weaknesses": ["Ignores the score, rosters, and injuries."],
}


class Model:
    def __init__(self):
        self.rating, self.played = {}, {}

    def start_season(self, season, teams):
        """`teams` maps each team to its "conference" and "returning" share of minutes, which may be None."""
        self.rating = {team: 0.75 * self.rating.get(team, 0) for team in teams}
        self.played = dict.fromkeys(teams, 0)

    def predict(self, games):
        """One (probability, low, high) for each game: the home team's chance and its 80% range."""
        return [self.chance(game) for game in games.itertuples()]

    def learn(self, games):
        """The same games, now with home_points and away_points."""
        for game in games.itertuples():
            won = game.home_points > game.away_points
            change = 40 * (won - self.chance(game)[0])
            self.rating[game.home] += change
            self.rating[game.away] -= change
            self.played[game.home] += 1
            self.played[game.away] += 1

    def chance(self, game):
        gap = self.rating[game.home] - self.rating[game.away] + 80 * game.at_home
        unsure = 60 + 120 / (1 + min(self.played[game.home], self.played[game.away]))
        return tuple(1 / (1 + 10 ** (-(gap + shift) / 400)) for shift in (0, -unsure, unsure))
```

Your model gets one day at a time: first `predict`, then `learn`. Before the games, it can see `date`, `day`, `season`, `home`, `away`, `home_conference`, `away_conference`, `at_home`, and `postseason`. Teams are ids.

You may use NumPy and pandas. Do not read files or use the network. For other data, open an issue first so we can check its license.

## 2. Test it

Get a [free data key](https://collegebasketballdata.com/key) and save it as `CBBD_API_KEY`. The first run downloads the history, which uses about 180 of the 1,000 free calls you get each month.

```bash
pip install -e ".[dev]"
python scripts/test_model.py my_elo
```

This scores 2010-2023. Change your model and run it again as often as you like. When you are done, run the final test once:

```bash
python scripts/test_model.py my_elo --final
```

This scores 2016-2026, shows 2024-2026 on its own, and writes the model card. Only 2024-2026 is new to your model, and only once. The live record is the fairest test.

## 3. Open a pull request

Include your file, the files the final test wrote, and a section in [experiments/cbb.md](../experiments/cbb.md) with everything you tried, **including what did not help**. Say how many times you ran the final test. We read the code, run the test again, and merge it if:

- it beats `cbb-home-rate`
- it uses nothing from after each prediction
- it is short enough to review, and you agree to the MIT License

After that, it predicts every game each morning, in a job that cannot write to this repo. To improve it, change `version` in the same file. The new version gets its own row, and the old scores stay.

**No better model? Send the log anyway.** A pull request that only adds failed ideas is welcome.

## What to expect

- Your model starts as **proposed**. The prediction tool answers with the primary model. Yours can take its place by clearly beating it over at least 1,000 live games. [The rules, including when models retire](model-status.md).
- We test the probabilities. We do not yet test the ranges of contributed models, and the card says so.
- With many models, one will look best by luck. Look at the margin of error in `summary.json` before you believe a ranking.
- Baseball models are added a different way. See [AGENTS.md](../AGENTS.md#build-on-a-model).
