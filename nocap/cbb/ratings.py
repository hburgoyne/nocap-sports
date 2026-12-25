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
    noise: float = 100.0  # variance of one game's margin around the expected margin
    home: float = 3.5  # home advantage, in points
    drift: float = 0.02  # variance each team gains per day in season
    keep: float = 0.7  # share of last season's rating, relative to its conference, that carries over
    summer: float = 15.0  # variance each team gains between seasons
    league: float = 0.0  # variance each conference gains between seasons, shared by its teams
    newcomer: float = 40.0  # variance of a team with no history
    continuity: float = 9.0  # points between a team that kept everyone and one that kept nobody


class Ratings:
    def __init__(self, settings=Settings()):
        self.settings = settings
        self.season = None
        self.day = None
        self.index = {}  # team id -> position in the arrays
        self.rating = np.zeros(0)
        self.spread = np.zeros((0, 0))

    def start_season(self, season, conferences, returning):
        """Carry ratings into a new season.

        `conferences` maps each team to its new conference, and `returning` maps
        teams to the share of last season's minutes that came back.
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
        back = np.array([returning.get(t, np.nan) for t in teams])
        usual = np.nanmean(back) if np.isfinite(back).any() else 0.0
        self.rating = move * np.nan_to_num(rating) + (1 - move) * middle
        self.rating += known * s.continuity * np.nan_to_num(back - usual)
        self.spread = carry @ spread @ carry.T + s.league * same
        self.spread[np.diag_indices(len(teams))] += np.where(known, s.summer, s.newcomer)
        self.index = {t: i for i, t in enumerate(teams)}
        self.season, self.day = season, None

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
        pull = self.spread[:, h] - self.spread[:, a]
        gain = pull / (self.settings.noise + variance)
        self.rating += gain * (margin - self.settings.home * at_home - gap)
        self.spread -= np.outer(gain, pull)
