"""Team and starting pitcher ratings that move through time.

`Ratings.features(...)` reads the current ratings, and `Ratings.update(...)`
changes them once a result is known. `build_features` keeps those two steps in
the right order, so no game can see its own result or any later one.
"""

import heapq
from collections import defaultdict
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

FEATURES = ["elo_diff", "run_diff", "starter_diff"]


@dataclass(frozen=True)
class Settings:
    """Chosen on 2005-2014 only. See scripts/tune.py."""

    elo_k: float = 4.0  # how far one result moves a team's Elo rating
    elo_keep: float = 0.7  # share of the Elo rating kept between seasons
    run_rate: float = 0.006  # how far one game moves a team's run rating
    run_keep: float = 0.8
    starter_decay: float = 0.99  # weight kept by older starts, per new start
    starter_prior: float = 90.0  # average starts mixed in, to steady small samples
    starter_keep: float = 0.5  # share of starter weight kept between seasons


ELO_HOME = 24.0  # home advantage inside the Elo update
RUNS_HOME = 0.15  # home advantage in runs inside the run rating update


def expected_runs(row, side):
    """Runs a batting line is usually worth. Less noisy than the actual score."""
    single = row[f"{side}_h"] - row[f"{side}_d"] - row[f"{side}_t"] - row[f"{side}_hr"]
    outs = row[f"{side}_ab"] - row[f"{side}_h"]
    return (
        0.47 * single + 0.78 * row[f"{side}_d"] + 1.09 * row[f"{side}_t"]
        + 1.40 * row[f"{side}_hr"] + 0.33 * (row[f"{side}_bb"] + row[f"{side}_hbp"])
        - 0.10 * outs
    )


def fielding_independent(row, batting, pitching):
    """Home runs, walks, and strikeouts allowed, per nine innings. Lower is better."""
    outs = max(row[f"{pitching}_outs"], 1)
    points = (
        13 * row[f"{batting}_hr"] + 3 * (row[f"{batting}_bb"] + row[f"{batting}_hbp"])
        - 2 * row[f"{batting}_k"]
    )
    return 3 * points / outs


class Ratings:
    def __init__(self, settings=Settings()):
        self.settings = settings
        self.season = None
        self.elo = defaultdict(float)
        self.runs = defaultdict(float)
        self.starters = {}  # id -> [weighted total, weight]
        self.team_starters = defaultdict(float)  # usual quality of a team's starters
        self.league = None  # running league average of fielding_independent

    def start_season(self, season):
        """Pull ratings part of the way back to average between seasons."""
        if self.season == season:
            return
        if self.season is not None:
            s = self.settings
            for team in self.elo:
                self.elo[team] *= s.elo_keep
            for team in self.runs:
                self.runs[team] *= s.run_keep
            for team in self.team_starters:
                self.team_starters[team] *= s.run_keep
            for record in self.starters.values():
                record[0] *= s.starter_keep
                record[1] *= s.starter_keep
        self.season = season

    def starter(self, pitcher):
        """Quality above an average starter. Unknown pitchers count as average."""
        total, weight = self.starters.get(pitcher, (0.0, 0.0))
        return total / (weight + self.settings.starter_prior)

    def features(self, home, away, home_starter=None, away_starter=None):
        def above_usual(pitcher, team):
            if pitcher is None:
                return 0.0  # assume the team's usual quality
            return self.starter(pitcher) - self.team_starters[team]

        return {
            "elo_diff": (self.elo[home] - self.elo[away]) / 100,
            "run_diff": self.runs[home] - self.runs[away],
            "starter_diff": above_usual(home_starter, home) - above_usual(away_starter, away),
        }

    def update(self, row):
        s, home, away = self.settings, row["home"], row["away"]

        gap = self.elo[home] - self.elo[away] + ELO_HOME
        surprise = row["home_win"] - 1 / (1 + 10 ** (-gap / 400))
        self.elo[home] += s.elo_k * surprise
        self.elo[away] -= s.elo_k * surprise

        margin = expected_runs(row, "home") - expected_runs(row, "away")
        surprise = np.clip(margin, -8, 8) - (self.runs[home] - self.runs[away] + RUNS_HOME)
        self.runs[home] += s.run_rate * surprise
        self.runs[away] -= s.run_rate * surprise

        for side, other in (("home", "away"), ("away", "home")):
            allowed = fielding_independent(row, batting=other, pitching=side)
            if self.league is None:
                self.league = allowed
            quality = self.league - allowed
            self.league += 0.0005 * (allowed - self.league)

            team, pitcher = row[side], row[f"{side}_starter"]
            record = self.starters.setdefault(pitcher, [0.0, 0.0])
            record[0] = s.starter_decay * record[0] + quality
            record[1] = s.starter_decay * record[1] + 1
            self.team_starters[team] += 0.03 * (self.starter(pitcher) - self.team_starters[team])

    def to_dict(self, keep_weight=0.5):
        """Plain values that can be saved as JSON."""
        return {
            "settings": asdict(self.settings),
            "season": self.season,
            "elo": {k: round(v, 3) for k, v in sorted(self.elo.items())},
            "runs": {k: round(v, 5) for k, v in sorted(self.runs.items())},
            "team_starters": {k: round(v, 5) for k, v in sorted(self.team_starters.items())},
            "starters": {
                k: [round(v[0], 4), round(v[1], 4)]
                for k, v in sorted(self.starters.items())
                if v[1] >= keep_weight
            },
            "league": self.league,
        }

    @classmethod
    def from_dict(cls, saved):
        ratings = cls(Settings(**saved["settings"]))
        ratings.season, ratings.league = saved["season"], saved["league"]
        ratings.elo.update(saved["elo"])
        ratings.runs.update(saved["runs"])
        ratings.team_starters.update(saved["team_starters"])
        ratings.starters = {k: list(v) for k, v in saved["starters"].items()}
        return ratings


def build_features(games, settings=Settings()):
    """Features for every game, using only results known before that date.

    Results are held until the date has passed. That covers both games of a
    doubleheader, and suspended games that finish weeks later.
    """
    ratings = Ratings(settings)
    waiting, rows = [], []
    for i, row in enumerate(games.to_dict("records")):
        while waiting and waiting[0][0] < row["date"]:
            ratings.update(heapq.heappop(waiting)[2])
        ratings.start_season(row["season"])
        rows.append(
            ratings.features(row["home"], row["away"], row["home_starter"], row["away_starter"])
        )
        heapq.heappush(waiting, (row["known_on"], i, row))
    while waiting:
        ratings.update(heapq.heappop(waiting)[2])
    return pd.DataFrame(rows, index=games.index), ratings
