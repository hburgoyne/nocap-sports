"""Team and starting pitcher ratings that move through time.

`Ratings.features(...)` reads the current ratings, and `Ratings.update(...)`
changes them once a result is known. `build_features` in backtest.py keeps those
two steps in the right order, so no game can see its own result or any later one.
"""

from collections import defaultdict
from dataclasses import asdict, dataclass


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
MOST_RUNS = 5  # bigger wins count as this many runs when only the score is known


def expected_runs(row, side):
    """Runs a batting line is usually worth. Less noisy than the actual score."""
    single = row[f"{side}_h"] - row[f"{side}_d"] - row[f"{side}_t"] - row[f"{side}_hr"]
    outs = row[f"{side}_ab"] - row[f"{side}_h"]
    return (
        0.47 * single + 0.78 * row[f"{side}_d"] + 1.09 * row[f"{side}_t"]
        + 1.40 * row[f"{side}_hr"] + 0.33 * (row[f"{side}_bb"] + row[f"{side}_hbp"])
        - 0.10 * outs
    )


def run_margin(row):
    """How much better the home team played, in runs, beyond home advantage."""
    margin = expected_runs(row, "home") - expected_runs(row, "away")
    return max(-8, min(8, margin)) - RUNS_HOME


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

    def _move_teams(self, home, away, home_win, margin):
        s = self.settings
        gap = self.elo[home] - self.elo[away] + ELO_HOME
        surprise = home_win - 1 / (1 + 10 ** (-gap / 400))
        self.elo[home] += s.elo_k * surprise
        self.elo[away] -= s.elo_k * surprise

        surprise = margin - (self.runs[home] - self.runs[away])
        self.runs[home] += s.run_rate * surprise
        self.runs[away] -= s.run_rate * surprise

    def update_score(self, row):
        """Learn about both teams from the final score alone, which is all we have during a season."""
        margin = row["home_runs"] - row["away_runs"]
        capped = max(-MOST_RUNS, min(MOST_RUNS, margin)) - RUNS_HOME
        self._move_teams(row["home"], row["away"], int(margin > 0), capped)

    def update(self, row):
        """Learn from the full box score, which arrives after the season."""
        s = self.settings
        self._move_teams(row["home"], row["away"], row["home_win"], run_margin(row))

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
