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
