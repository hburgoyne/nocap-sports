"""Team ratings in points, each with its own uncertainty.

A Kalman filter: every team has a rating and a variance. A result moves a
rating more when we knew less about the team, and shrinks the variance. Time
and the off-season grow it again.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    noise: float = 110.0  # variance of one game's margin around the expected margin
    home: float = 3.5  # home advantage, in points
    drift: float = 0.05  # variance a team gains per day in season
    keep: float = 0.8  # share of last season's rating, relative to its conference, that carries over
    summer: float = 20.0  # variance a team gains between seasons
    newcomer: float = 60.0  # variance of a team with no history
    continuity: float = 0.0  # points gained by a team that kept everyone, against one that kept nobody
    turnover: float = 0.0  # extra summer variance for a team that kept nobody


class Ratings:
    def __init__(self, settings=Settings()):
        self.settings = settings
        self.season = None
        self.teams = {}  # id -> [rating, variance, day last updated]

    def start_season(self, season, conferences, returning):
        """`conferences` maps each team to its conference in the new season, and
        `returning` to the share of last season's minutes that came back."""
        if season == self.season:
            return
        self.season = season
        s, groups = self.settings, {}
        for team, conference in conferences.items():
            if team in self.teams:
                groups.setdefault(conference, []).append(self.teams[team][0])
        overall = min((sum(g) / len(g) for g in groups.values()), default=0.0)
        usual = sum(returning.values()) / len(returning) if returning else 0.0
        fresh = {}
        for team, conference in conferences.items():
            group = groups.get(conference)
            middle = sum(group) / len(group) if group else overall
            if team in self.teams:
                rating, variance, _ = self.teams[team]
                back = returning.get(team, usual)
                fresh[team] = [
                    middle + s.keep * (rating - middle) + s.continuity * (back - usual),
                    s.keep**2 * variance + s.summer + s.turnover * (1 - back),
                    None,
                ]
            else:
                fresh[team] = [middle, s.newcomer, None]
        self.teams = fresh

    def variance(self, team, day):
        _, variance, last = self.teams[team]
        return variance + (self.settings.drift * (day - last) if last is not None else 0.0)

    def features(self, home, away, day):
        return {
            "gap": self.teams[home][0] - self.teams[away][0],
            "home_variance": self.variance(home, day),
            "away_variance": self.variance(away, day),
        }

    def update(self, game):
        home, away, day = game["home"], game["away"], game["day"]
        f = self.features(home, away, day)
        a, b = f["home_variance"], f["away_variance"]
        total = self.settings.noise + a + b
        miss = game["margin"] - self.settings.home * game["at_home"] - f["gap"]
        self.teams[home] = [self.teams[home][0] + a / total * miss, a - a * a / total, day]
        self.teams[away] = [self.teams[away][0] - b / total * miss, b - b * b / total, day]
