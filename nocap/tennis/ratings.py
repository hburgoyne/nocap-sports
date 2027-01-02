"""Player ratings that move forward in time, one day of matches after another.

Each player has an overall level and how much better or worse they are on each
surface. We keep how sure we are of all four numbers, and every result moves the
less certain ones more. Everything is in points: the share of games won minus the
share lost, in percent, mixed with who won.
"""

from dataclasses import dataclass

SURFACES = ("hard", "clay", "grass")


@dataclass(frozen=True)
class Settings:
    noise: float = 900.0  # variance of one result around what the ratings expect
    newcomer: float = 250.0  # variance of a player nobody has seen
    start: float = -15.0  # a newcomer's level, where 0 is about an average tour player
    drift: float = 0.25  # variance added each day, because players change
    surface: float = 40.0  # variance of a player's own surface differences
    surface_drift: float = 0.02
    win: float = 15.0  # points for winning, on top of the games
    five: float = 1.0  # noise in a best-of-five match, as a share of the usual noise


class Ratings:
    def __init__(self, settings):
        self.settings = settings
        self.level, self.spread, self.seen = {}, {}, {}  # player: four levels, their 4x4 covariance, and the last day updated

    def at(self, player, day):
        """A player's levels and covariance on a day, which must not be before the last one."""
        s = self.settings
        if player not in self.level:
            return [s.start, 0.0, 0.0, 0.0], [[s.newcomer if i == j == 0 else s.surface if i == j else 0.0 for j in range(4)] for i in range(4)]
        spread, days = self.spread[player], day - self.seen[player]
        if days > 0:
            spread = [row[:] for row in spread]
            spread[0][0] = min(spread[0][0] + s.drift * days, max(s.newcomer, spread[0][0]))
            for i in (1, 2, 3):
                spread[i][i] = min(spread[i][i] + s.surface_drift * days, max(s.surface, spread[i][i]))
        return self.level[player], spread

    def compare(self, a, b, day, surface):
        """How many points better `a` is than `b` on a surface, and the variance of that. An unknown surface counts as none of them."""
        k = SURFACES.index(surface) + 1 if surface in SURFACES else None
        (x, p), (y, q) = self.at(a, day), self.at(b, day)
        return strength(x, k) - strength(y, k), doubt(p, k) + doubt(q, k)

    def on(self, player, day, surface):
        """One player's level on a surface."""
        return strength(self.at(player, day)[0], SURFACES.index(surface) + 1 if surface in SURFACES else None)

    def load(self, player, level, spread, day):
        """Take in a published player. `spread` holds row i of the covariance up to column i."""
        self.level[player], self.seen[player] = level, day
        self.spread[player] = [[spread[max(i, j)][min(i, j)] for j in range(4)] for i in range(4)]

    def update(self, a, b, day, surface, result, five=False):
        """Learn from one result, in points for `a`."""
        k = SURFACES.index(surface) + 1 if surface in SURFACES else None
        states = [self.at(a, day), self.at(b, day)]
        pulls = [[row[0] + (row[k] if k else 0.0) for row in spread] for _, spread in states]
        total = self.settings.noise * (self.settings.five if five else 1) + sum(doubt(spread, k) for _, spread in states)
        miss = result - strength(states[0][0], k) + strength(states[1][0], k)
        for player, (level, spread), pull, sign in zip((a, b), states, pulls, (1, -1)):
            gain = [v / total for v in pull]
            self.level[player] = [v + sign * g * miss for v, g in zip(level, gain)]
            self.spread[player] = [[v - g * w for v, w in zip(row, pull)] for row, g in zip(spread, gain)]
            self.seen[player] = day


def strength(level, k):
    return level[0] + (level[k] if k else 0.0)


def doubt(spread, k):
    return spread[0][0] + (spread[k][k] + 2 * spread[0][k] if k else 0.0)
