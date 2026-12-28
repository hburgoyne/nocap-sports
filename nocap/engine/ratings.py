"""Team ratings in points, with the uncertainty of every pair of teams.

A Kalman filter. It keeps one rating per team and a covariance matrix, so it
knows that two teams with many shared opponents can be compared closely, and
two teams from separate leagues cannot. Results shrink the uncertainty. Time
and the off-season grow it again.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Settings:
    """The defaults are `cbb-roster-ratings`. Each league's models are in its models.py."""

    noise: float = 105.0  # variance of one game's margin around the expected margin
    home: float = 3.5  # home advantage, in points
    drift: float = 0.02  # variance each team gains per day in season
    keep: float = 0.7  # share of last season's rating, relative to its conference, that carries over
    summer: float = 12.0  # variance each team gains between seasons
    turnover: float = 15.0  # extra summer variance for a team that lost everyone, against one that lost nobody
    newcomer: float = 40.0  # variance of a team with no history
    # Points a roster is worth before the season, against the average roster. See data.rosters.
    back: float = 9.0  # for bringing back every minute of last season
    arrived: float = 5.5  # for a full team's minutes arriving from other schools
    origin: float = 0.4  # for each point their old teams were better than this one
    skill_back: float = 0.4  # for each point returning players were better than their teammates
    skill_new: float = 0.3  # the same, for players who arrived
    # A team's own home advantage: its average surprise at home, trusted more with more games.
    home_games: float = 80.0  # games before it counts for half. Infinity gives every team the same advantage.
    home_memory: float = 0.8  # how much each past season's home games still count
    tired: float = 0.0  # points a team loses when it also played the day before
    news: float = 0.0  # how much to count what a league's data says about players. 1 counts it in full


class Ratings:
    def __init__(self, settings=Settings()):
        self.settings = settings
        self.season = None
        self.day = None
        self.index = {}  # team id -> position in the arrays
        self.rating = np.zeros(0)
        self.spread = np.zeros((0, 0))
        self.at_home = {}  # team id -> total surprise at home, in points, and number of games
        self.last_played = {}  # team id -> day of its latest game

    def start_season(self, season, conferences, rosters):
        """Carry ratings into a new season.

        `conferences` maps each team to its new conference, and `rosters` maps
        teams to what is known about their players (data.rosters).
        """
        if season == self.season:
            return
        s, teams = self.settings, list(conferences)
        leagues = np.array([conferences[t] for t in teams])
        old = np.array([self.index.get(t, -1) for t in teams])
        known = old >= 0
        rating = np.where(known, self.rating[old] if known.any() else 0.0, np.nan)
        spread = np.zeros((len(teams), len(teams)))
        if known.any():
            spread = self.spread[np.ix_(old, old)] * np.outer(known, known)

        same = leagues[:, None] == leagues
        # Each team moves part of the way to its conference's average.
        share = same & known
        count = share.sum(axis=1)
        average = np.divide(share, count[:, None], out=np.zeros(share.shape), where=count[:, None] > 0)
        middle = average @ np.nan_to_num(rating)
        if known.any():
            middle[count == 0] = middle[count > 0].min()
        move = np.where(known, s.keep, 0.0)
        carry = np.diag(move) + (1 - move)[:, None] * average
        lost = -_against_average([rosters[t]["back"] if t in rosters else np.nan for t in teams])
        points = _against_average([self._roster_points(t, rosters.get(t)) for t in teams])
        self.rating = move * np.nan_to_num(rating) + (1 - move) * middle + known * points
        summer = s.summer + np.maximum(s.turnover * lost, -s.summer / 2)
        self.spread = carry @ spread @ carry.T
        self.spread[np.diag_indices(len(teams))] += np.where(known, summer, s.newcomer)
        self.at_home = {t: (s.home_memory * total, s.home_memory * n) for t, (total, n) in self.at_home.items()}
        self.index = {t: i for i, t in enumerate(teams)}
        self.season, self.day = season, None

    def _roster_points(self, team, roster):
        if roster is None:
            return np.nan
        s, was = self.settings, lambda t: self.rating[self.index[t]]
        better = sum(
            share * (was(old) - was(team)) for old, share in roster["from"].items()
            if old in self.index and team in self.index
        )
        return (
            s.back * roster["back"] + s.arrived * sum(roster["from"].values()) + s.origin * better
            + s.skill_back * roster["skill_back"] + s.skill_new * roster["skill_new"]
        )

    def home_edge(self, team):
        """Points this team's home advantage is worth beyond everyone else's."""
        total, n = self.at_home.get(team, (0.0, 0))
        return total / (n + self.settings.home_games)

    def edge(self, home, away, at_home):
        """Points for the home team that are about this game, not about how good the teams are."""
        points = at_home * self.home_edge(home)
        if self.settings.tired:
            home_tired, away_tired = (self.last_played.get(team) == self.day - 1 for team in (home, away))
            points += self.settings.tired * (away_tired - home_tired)
        return points

    def move_to(self, day):
        """Let time pass: every team may have changed since the last results."""
        if self.day is not None and day > self.day:
            self.spread[np.diag_indices(len(self.rating))] += self.settings.drift * (day - self.day)
        self.day = max(day, self.day or day)

    def compare(self, home, away):
        """Expected margin at a neutral site, and the variance of our error in it."""
        h, a = self.index[home], self.index[away]
        p = self.spread
        return self.rating[h] - self.rating[a], p[h, h] + p[a, a] - 2 * p[h, a]

    def update(self, home, away, at_home, margin):
        h, a = self.index[home], self.index[away]
        gap, variance = self.compare(home, away)
        edge = self.edge(home, away, at_home)
        surprise = margin - self.settings.home * at_home - gap - edge
        if at_home:
            total, n = self.at_home.get(home, (0.0, 0))
            self.at_home[home] = (total + surprise + self.home_edge(home), n + 1)
        pull = self.spread[:, h] - self.spread[:, a]
        gain = pull / (self.settings.noise + variance)
        self.rating += gain * surprise
        self.spread -= np.outer(gain, pull)
        self.last_played |= {home: self.day, away: self.day}


def _against_average(values):
    """Each value minus the average. Teams with no value get zero."""
    values = np.array(values, dtype=float)
    return np.nan_to_num(values - np.nanmean(values)) if np.isfinite(values).any() else np.zeros(len(values))
