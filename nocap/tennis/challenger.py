"""A second tennis forecast that we save privately each day, to compare with the published one on new matches.

It adds two things the ratings do not know: whether a player is back from a long break,
and how past meetings went. Both helped a little on 2011-2022 (`layoff-and-meetings` in
experiments/tennis.md). Nothing here reaches the tool or the public record. The rules for
comparing the two are in docs/tennis-challenger.md. Do not change a number here while we
collect: a changed model needs a new version, and starts again.
"""

import math

from nocap.catalog import MODELS_DIR, load
from nocap.stats import expit, range80
from nocap.tennis.models import SETTINGS, model
from nocap.tennis.predictor import DAY_ONE, chance, rating_gap, steepness

VERSION = "0.1.0"
AGAINST = "0.1.0"  # the version of the published model that it is compared with
BREAK = 60  # days without a completed match. More than this is a long break
# Fitted like the published weights, on main-draw matches of 2022-2026: experiments/tennis.py TOUR freeze
WEIGHTS = {"atp": (1.65989, 0.7115, -0.30264, 0.13546), "wta": (1.43321, 0.0, -0.21484, 0.07268)}
# Range only: how much more our error about a player varies in the first match after a break, in points squared, and the
# share of that left after each match played. Chosen on 2011-2022: experiments/tennis.py TOUR breaks
RETURN = {"atp": (14.0, 0.9), "wta": (22.0, 0.9)}
MATCHES_BACK = 6  # after this many, the extra is gone


def names(tour):
    """The two private models: the new forecast, and the published one with a wider range after a break."""
    return f"{tour}-breaks-and-meetings", f"{tour}-wider-after-breaks"


class Memory:
    """What the completed matches so far say about breaks and past meetings. Feed it a whole day at a time, after asking about that day."""

    def __init__(self):
        self.last, self.since, self.met = {}, {}, {}  # player: last day played, and matches since a long break. Pair: wins minus losses

    def away(self, player, day):
        """Whether a player is back from a long break. Someone we have never seen is not."""
        return day - self.last.get(player, day) > BREAK

    def features(self, a, b, day):
        """Long breaks and past meetings, each from a's side, so that swapping the players swaps the sign."""
        met = self.met.get((a, b), 0)
        return [float(self.away(a, day) - self.away(b, day)), math.copysign(math.log1p(abs(met)), met)]

    def matches_back(self, player, day):
        """Matches completed since the last long break: 0 for the first one back, and None if there was no break."""
        return 0 if self.away(player, day) else self.since.get(player)

    def learn(self, a, b, day, a_won):
        for player in (a, b):
            back = self.matches_back(player, day)
            if back is not None:
                self.since[player] = back + 1
            self.last[player] = day
        for pair, won in (((a, b), a_won), ((b, a), not a_won)):
            self.met[pair] = self.met.get(pair, 0) + (1 if won else -1)


def remember(matches):
    """Everything up to the last completed match. Takes what data.load returns."""
    memory = Memory()
    for a, b, day, won in zip(matches["a"], matches["b"], matches["day"], matches["home_win"]):
        memory.learn(a, b, day, bool(won))
    return memory


def extra(memory, player, day, tour):
    """How much wider to make the variance for one player who is back from a break, in points squared."""
    first, left = RETURN[tour]
    back = memory.matches_back(player, day)
    return 0.0 if back is None or back >= MATCHES_BACK else first * left**back


def forecast(a, b, ids, day, surface, five, ratings, memory):
    """Both private models for one match: {name: (p, low, high)}. `a` and `b` are the published ids, and `ids` the source's.

    Everything but the additions comes from the published ratings and weights, exactly as in the published forecast.
    """
    tour, number = ratings["league"], (day - DAY_ONE).days
    settings, weights = SETTINGS[tour], WEIGHTS[tour]
    gap, variance, _ = rating_gap(a, b, day, surface, ratings)
    steep, scaled = steepness(five, settings) ** 2, gap / (settings.noise + variance) ** 0.5
    p = expit(weights[0] * scaled + weights[1] * scaled * five + sum(w * x for w, x in zip(weights[2:], memory.features(*ids, number))))
    published, _ = chance(gap, variance, five, settings, load(MODELS_DIR / model(tour) / "weights.json"))
    wide = variance + sum(extra(memory, player, number, tour) for player in ids)
    return {name: (float(p), *map(float, range80(p, v * steep))) for name, p, v in zip(names(tour), (p, published), (variance, wide))}
