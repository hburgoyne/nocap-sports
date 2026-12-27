"""Test an idea for the college basketball model against our current one.

    python experiments/cbb.py                       # rerun every idea in the list
    python experiments/cbb.py league rest           # only ideas whose names start with these words
    python experiments/cbb.py --on cbb-team-ratings # start from an older model

cbb.md says what each idea found. To try your own, add a line to `ideas`, run
it, and log the row it prints, whether or not it helped.

Predicts 2010-2023 walk-forward. Later seasons are never loaded here: they are
kept to check a finished model. Needs CBBD_API_KEY.
"""

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # one process per idea is faster

import argparse
import json
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from backtest_cbb import load  # noqa: E402

from nocap.cbb import data  # noqa: E402
from nocap.cbb.predictor import DEFAULT  # noqa: E402
from nocap.cbb.ratings import SETTINGS, Ratings  # noqa: E402
from nocap.scoring import compare, log_loss  # noqa: E402
from nocap.stats import expit, fit_logistic  # noqa: E402

SEASONS = range(2010, 2024)
W = {}  # games, conferences, rosters, and the starting model's results, shared by every process


def ideas(settings):
    """name: (options for `rate`, options for `predict`). `settings` belong to the starting model."""

    def s(**changes):
        return {"settings": replace(settings, **changes)}, {}

    return {
        # Rosters
        "no-rosters": s(back=0, arrived=0, origin=0, skill_back=0, skill_new=0, turnover=0),
        "no-transfers": s(arrived=0, origin=0, skill_new=0),
        "no-skill": s(skill_back=0, skill_new=0),
        "more-back": s(back=12),
        "more-arrived": s(arrived=8),
        "more-origin": s(origin=0.6),
        "more-skill": s(skill_back=0.6, skill_new=0.6),
        "win-shares": ({"rosters": lambda r: ((r.get("winShares") or {}).get("totalPer40") or 0) * 100}, {}),
        "porpag": ({"rosters": lambda r: (r.get("PORPAG") or 0) * 5}, {}),
        "recruits-half": ({"points": recruits(0.5)}, {}),
        "recruits": ({"points": recruits(1)}, {}),
        "recruits-double": ({"points": recruits(2)}, {}),
        "unknown-players": ({"points": unknown_players(0.3)}, {}),
        # How sure we are
        "no-turnover": s(turnover=0),
        "more-turnover": s(turnover=25),
        "league-shock": ({"league": 2}, {}),
        "early-drift-3x": ({"early": 3}, {}),
        "early-drift-6x": ({"early": 6}, {}),
        "noise-recent": ({"noise": recent_noise}, {}),
        "noise-pace": ({"noise": lambda g: settings.noise * pace(g)}, {}),
        # Home advantage
        "same-home-edge": s(home_games=float("inf")),
        "home-edge-30": s(home_games=30),
        "home-edge-200": s(home_games=200),
        "home-early": ({}, {"extra": lambda g, r: g["at_home"] * (g["date"] // 100 % 100 > 10)}),
        "home-in-league": ({}, {"extra": lambda g, r: g["at_home"] * (g["home_conference"] == g["away_conference"])}),
        # What to learn from a result
        "blowouts-12": ({"learn": halve_beyond(12)}, {}),
        "blowouts-18": ({"learn": halve_beyond(18)}, {}),
        "blowouts-25": ({"learn": halve_beyond(25)}, {}),
        "margin-per-point": ({"learn": lambda g: g["margin"] * (138 / (g["home_points"] + g["away_points"])) ** 0.5}, {}),
        # Turning ratings into a probability
        "fit-3-seasons": ({}, {"window": 3}),
        "fit-5-seasons": ({}, {"window": 5}),
        "fit-all-seasons": ({}, {"window": 20}),
        "favorites-curve": ({}, {"extra": lambda g, r: r["gap"] * r["gap"].abs() / (r["noise"] + r["variance"])}),
        "postseason": ({}, {"extra": lambda g, r: g["postseason"] * r["gap"] / 10}),
        "rest-days": ({}, {"extra": lambda g, r: (lambda h, a: (h - a) / 7)(*rest(g))}),
        "back-to-back": ({}, {"extra": lambda g, r: (lambda h, a: (h == 1) * 1.0 - (a == 1))(*rest(g))}),
        # The basic settings
        "less-summer": s(summer=9), "more-summer": s(summer=15),
        "less-kept": s(keep=0.65), "more-kept": s(keep=0.75),
        "less-drift": s(drift=0.01), "more-drift": s(drift=0.04),
        "less-noise": s(noise=100), "more-noise": s(noise=110),
        "less-home": s(home=3.0), "more-home": s(home=4.0),
    }


def rate(settings=None, rosters=None, points=None, learn=None, noise=None, early=1, league=0):
    """Expected margin, its variance, and the noise for every game, from earlier results.

    rosters: another measure of a player's quality. points: more preseason points
    for each team. learn: the margin to learn from. noise: each game's noise.
    early: how much faster teams change in the first 45 days. league: variance a
    conference shares each summer.
    """
    settings = settings or W["settings"]
    games, ratings, rows = W["games"], Ratings(settings), []
    learned = games["margin"] if learn is None else learn(games)
    noises = pd.Series(settings.noise, games.index) if noise is None else noise(games)
    facts = W["rosters"] if rosters is None else read_rosters(rosters)
    for (season, day), today in games.groupby(["season", "day"], sort=True):
        if season != ratings.season:
            known = set(ratings.index)
            ratings.start_season(season, W["conferences"][season], facts.get(season, {}))
            opening = day
            if points and known:
                for team, more in points(season, known).items():
                    ratings.rating[ratings.index[team]] += more
            if league:
                names = np.array([W["conferences"][season][t] for t in ratings.index])
                ratings.spread += league * (names[:, None] == names)
        if ratings.day is not None and day - opening < 45:
            ratings.spread[np.diag_indices(len(ratings.rating))] += settings.drift * (early - 1) * (day - ratings.day)
        ratings.move_to(day)
        today = list(zip(today.index, today["home"], today["away"], today["at_home"]))
        for i, home, away, at_home in today:
            gap, variance = ratings.compare(home, away)
            rows.append((i, gap + at_home * ratings.home_edge(home), variance, noises[i]))
        for i, home, away, at_home in today:
            ratings.settings = replace(settings, noise=noises[i])
            ratings.update(home, away, at_home, learned[i])
        ratings.settings = settings
    return pd.DataFrame(rows, columns=["game", "gap", "variance", "noise"]).set_index("game").loc[games.index]


def predict(rated, window=10, extra=None):
    """Fit the weights on earlier seasons only, then predict each season. `extra` adds one input."""
    games = W["games"]
    scale = np.sqrt(rated["noise"] + rated["variance"])
    x = np.column_stack([games["at_home"] / scale, rated["gap"] / scale, *([extra(games, rated)] if extra else [])])
    p = pd.Series(np.nan, games.index)
    for season in SEASONS:
        past = games["season"].between(season - window, season - 1).to_numpy()
        now = (games["season"] == season).to_numpy()
        p[now] = expit(x[now] @ fit_logistic(x[past], games.loc[past, "home_win"]))
    return p


def margin_loss(rated):
    """How badly each final margin was predicted, given how unsure we said we were."""
    games = W["games"]
    variance = rated["noise"] + rated["variance"]
    miss = games["margin"] - W["settings"].home * games["at_home"] - rated["gap"]
    return (np.log(variance) + miss**2 / variance) / 2


# ---------- what some ideas need ----------


def read_rosters(quality=lambda row: row.get("netRating")):
    return {s: data.rosters(s, W["conferences"][s], quality) for s in range(data.FIRST_SEASON + 1, max(SEASONS) + 1)}


def _new_players(season):
    """Each team's players with no college minutes last season."""
    minutes = json.loads((data.RAW / f"{season - 1}-minutes.json").read_text())
    played = {row["athleteId"] for row in minutes if row["minutes"]}
    listed = json.loads((data.RAW / f"{season}-rosters.json").read_text())
    return {t["teamId"]: {p["id"] for p in t["players"]} - played for t in listed if t["players"]}


def _against_average(values, known):
    values = {team: value for team, value in values.items() if team in known}
    usual = np.mean(list(values.values())) if values else 0
    return {team: value - usual for team, value in values.items()}


def recruits(worth):
    """Points for each 0.1 of a new player's recruiting rating above 0.87, a typical rated recruit."""

    def points(season, known):
        path = data.RAW / f"{season}-recruits.json"
        if not path.exists():
            path.write_text(json.dumps(data._get("recruiting/players", year=season - 1)))
        rated = {r["athleteId"]: r["rating"] for r in json.loads(path.read_text()) if r.get("athleteId")}
        return _against_average({
            team: worth * sum(max((rated.get(p) or 0) - 0.87, 0) * 10 for p in new)
            for team, new in _new_players(season).items() if team in W["conferences"][season]
        }, known)

    return points


def unknown_players(worth):
    """Points for each player with no college minutes last season, whoever he is."""
    return lambda season, known: _against_average({
        team: worth * len(new) for team, new in _new_players(season).items() if team in W["conferences"][season]
    }, known)


def halve_beyond(limit):
    """Count only half of any margin beyond `limit` points."""

    def learn(games):
        size = games["margin"].abs()
        return np.sign(games["margin"]) * np.minimum(size, limit + (size - limit) / 2)

    return learn


def recent_noise(games):
    """How far results landed from the starting model's expectations over the three seasons before."""
    now, settings = W["now"], W["settings"]
    miss = (games["margin"] - settings.home * games["at_home"] - now["gap"]) ** 2 - now["variance"]
    yearly = miss.groupby(games["season"]).mean()
    return games["season"].map({s: yearly.loc[max(s - 3, 2007) : s - 1].mean() if s > 2007 else settings.noise for s in yearly.index})


def _sides(games, value):
    """One row per team per game, in date order."""
    sides = [pd.DataFrame({"season": games["season"], "day": games["day"], "team": games[s], "value": value, "side": s})
             for s in ("home", "away")]
    return pd.concat(sides).sort_values("day", kind="stable")


def pace(games):
    """Points in the two teams' earlier games this season, against a usual game."""
    total = games["home_points"] + games["away_points"]
    usual = total.groupby(games["season"]).transform("mean")
    sides = _sides(games, total - usual)
    by_team = sides.groupby(["season", "team"])["value"]
    so_far = (by_team.cumsum() - sides["value"]) / (by_team.cumcount() + 5)
    return 1 + sum(so_far[sides["side"] == s].loc[games.index] for s in ("home", "away")) / usual


def rest(games):
    """Days since each side last played, up to a week."""
    sides = _sides(games, 0)
    days = sides.groupby(["season", "team"])["day"].diff().fillna(7).clip(1, 7)
    return tuple(days[sides["side"] == s].loc[games.index] for s in ("home", "away"))


def run(name):
    rating, prediction = ideas(W["settings"])[name]
    rated = rate(**rating) if rating else W["now"]
    table = W["games"].assign(new=predict(rated, **prediction), old=W["p"])
    table = table[table["season"].isin(SEASONS)]
    gain = log_loss(table["old"], table["home_win"]) - log_loss(table["new"], table["home_win"])
    better = int((gain.groupby(table["season"]).mean() > 0).sum())
    margin = (margin_loss(W["now"]) - margin_loss(rated))[table.index].mean()

    def show(games):
        found = compare(games, "new", "old")
        gain, (low, high) = found["log_loss_gain"] * 1000, (1000 * x for x in found["interval_95"])
        return f"{gain:+.2f} ({low:+.2f} to {high:+.2f})"

    return f"| `{name}` | {show(table)} | {show(table[table['season'] >= 2021])} | {better} of {len(SEASONS)} | {margin * 1000:+.2f} |"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*")
    parser.add_argument("--on", choices=SETTINGS, default=DEFAULT)
    args = parser.parse_args()

    settings = SETTINGS[args.on]
    names = [n for n in ideas(settings) if not args.names or n.startswith(tuple(args.names))]
    games, conferences, rosters = load(range(data.FIRST_SEASON, max(SEASONS) + 1))
    W.update(settings=settings, games=games, conferences=conferences, rosters=rosters)
    W["now"] = rate()
    W["p"] = predict(W["now"])
    tested = games["season"].isin(SEASONS)
    loss = log_loss(W["p"][tested], games.loc[tested, "home_win"]).mean()
    print(f"{args.on}: log loss {loss:.5f} on {int(tested.sum()):,} games.\n")
    print("| Idea | Gain | Gain, 2021-2023 | Seasons better | Margin gain |\n|---|---|---|---|---|", flush=True)
    with Pool() as pool:
        for row in pool.imap(run, names):
            print(row, flush=True)


if __name__ == "__main__":
    main()
