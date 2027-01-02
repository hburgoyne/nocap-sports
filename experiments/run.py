"""Test an idea for a ratings model against our current one.

    python experiments/run.py cbb                       # rerun every idea in the list
    python experiments/run.py nba league rest           # only ideas whose names start with these words
    python experiments/run.py cbb --on cbb-team-ratings # start from an older model

cbb.md, cfb.md, nba.md, nfl.md, and nhl.md say what each idea found. To try your own, add a line to
`ideas`, run it, and log the row it prints, whether or not it helped.

Predicts each league's practice seasons walk-forward. Later seasons are never
loaded here: they are kept to check a finished model. The NFL needs no data key.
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
import nba_players  # noqa: E402
from league import parts  # noqa: E402

from nocap.engine.backtest import player_news  # noqa: E402
from nocap.engine.ratings import Ratings  # noqa: E402
from nocap.catalog import primary  # noqa: E402
from nocap.scoring import compare, log_loss  # noqa: E402
from nocap.stats import expit, fit_logistic  # noqa: E402

W = {}  # the league's data module and seasons, games, conferences, rosters, and the starting model's results, shared by every process


def ideas(league, settings):
    """name: (options for `rate`, options for `predict`). `settings` belong to the starting model."""

    def s(**changes):
        return {"settings": replace(settings, **changes)}, {}

    def news(**changes):
        return {"news": changes}, {}

    def lineup(**changes):  # needs player stats: see nba_players.py
        return {"settings": replace(settings, news=1), "news": lambda games: nba_players.news(games, **changes)}, {}

    def out(track=False, worth=0.10, **changes):  # told who is out. Unless we `track` every past lineup, ratings learn from plain scores
        plain = {} if track else {"learn": lambda g: g["margin"] + g["home_news"] - g["away_news"]}
        return {"settings": replace(settings, news=1), "news": lambda games: nba_players.absences(games, worth, **changes), **plain}, {}

    def also(column):  # one more input: this column of nflverse's list of games, for the home team
        return {}, {"extra": lambda g, r: g["id"].map(column(W["data"].all_games().set_index("game_id"))).fillna(0) * g["at_home"]}

    only = {"cbb": {
        # Rosters
        "back-to-back": ({}, {"extra": lambda g, r: (lambda h, a: (h == 1) * 1.0 - (a == 1))(*rest(g))}),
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
        "no-turnover": s(turnover=0),
        "more-turnover": s(turnover=25),
        "home-in-league": ({}, {"extra": lambda g, r: g["at_home"] * (g["home_conference"] == g["away_conference"])}),
    }, "nba": {
        # Tired legs
        "back-to-back": ({}, {"extra": lambda g, r: (lambda h, a: (h == 1) * 1.0 - (a == 1))(*rest(g))}),
        "no-tired": s(tired=0),
        "less-tired": s(tired=settings.tired - 0.75),
        "more-tired": s(tired=settings.tired + 0.75),
        # The postseason
        "playoff-home": ({}, {"extra": lambda g, r: g["at_home"] * g["postseason"]}),
        "late-season": ({}, {"extra": lambda g, r: r["gap"] / 10 * (~g["postseason"] & g["date"].floordiv(100).mod(100).isin([4, 5]))}),
        "trades": ({"deadline": 3}, {}),
        "trades-more": ({"deadline": 8}, {}),
        "rest-advantage": ({}, {"extra": lambda g, r: (lambda h, a: (h.clip(upper=4) - a.clip(upper=4)) / 4)(*rest(g))}),
        "third-game-in-four-nights": ({}, {"extra": lambda g, r: (lambda h, a: h - a)(*busy(g))}),
        # Who plays. "played" and "listed" know this game's box score, which is hindsight. "last" does not.
        **{f"players-{name}-{size}": lineup(who=who, worth=worth) for name, who in (("played", "played"), ("listed", "listed"), ("last", 1), ("last-three", 3))
           for size, worth in (("third", 0.05), ("two-thirds", 0.10), ("full", 0.15), ("more", 0.20))},
        # Stats bought only now and then, but today's lineup known
        **{f"stale-{name}": lineup(worth=0.10, refresh=days) for name, days in
           (("never", 0), ("month", 30), ("two-months", 60), ("three-months", 90), ("yearly", "season"))},
        # An agent says who is out, and we know nothing else about past lineups
        **{f"out-within-{n}": out(within=n) for n in (1, 3, 5, 10, 20, 100)},
        **{f"out-worth-{name}": out(worth=worth) for name, worth in (("half", 0.05), ("less", 0.075), ("more", 0.15), ("double", 0.20))},
        **{f"out-cover-{name}": out(cover=cover, worth=worth) for name, cover, worth in
           (("some", 0.15, 0.10), ("some-more", 0.15, 0.15), ("average", 0.30, 0.15), ("average-more", 0.30, 0.20))},
        **{f"out-stats-{name}": out(refresh=days) for name, days in (("monthly", 30), ("quarterly", 90), ("yearly", "season"))},
        "out-with-returns": out(back=10),
        "out-rotation-10": out(rotation=10),
        "out-rotation-15": out(rotation=15),
        "out-rotation-25": out(rotation=25),
        "out-tracked": out(track=True, within=100),
        "out-tracked-more": out(track=True, within=100, worth=0.15),
        "players-played-no-deep-bench": lineup(rotation=18),
        "players-played-everyone": lineup(rotation=0),
        "players-played-trust-sooner": lineup(prior=200),
        "players-played-trust-later": lineup(prior=800),
        "players-played-longer-memory": lineup(memory=0.998),
        "players-played-shorter-memory": lineup(memory=0.985),
    }, "nfl": {
        # Quarterbacks
        "no-news": s(news=0),
        "last-weeks-quarterback": news(starter="last", missing=0),
        "last-weeks-quarterback-unless-out": news(starter="report", missing=0),
        "quarterback-worth-less": news(per_play=22),
        "quarterback-worth-more": news(per_play=38),
        "quarterback-trust-sooner": news(prior=125),
        "quarterback-trust-later": news(prior=500),
        "new-quarterback-average": news(unknown=0),
        "new-quarterback-worse": news(unknown=-0.15),
        # Everyone else
        "quarterback-only": news(missing=0),
        "missing-worth-half": news(missing=0.25),
        "missing-worth-double": news(missing=1),
        "missing-report-only": news(reserve=False),
        "missing-recent-role": news(memory=0.5),
        # The game
        "division": also(lambda g: g["div_game"]),
        "dome": also(lambda g: g["roof"].isin(["dome", "closed"]) * 1.0),
        "cold": also(lambda g: (g["temp"] < 35) * 1.0),
        "wind": also(lambda g: (g["wind"] >= 15) * 1.0),
        "bye": also(lambda g: (g["home_rest"] >= 13) * 1.0 - (g["away_rest"] >= 13)),
        "playoff-home": ({}, {"extra": lambda g, r: g["at_home"] * g["postseason"]}),
        "late-season": ({}, {"extra": lambda g, r: r["gap"] / 10 * (~g["postseason"] & (g["week"] >= 16))}),
        "blowouts-14": ({"learn": halve_beyond(14)}, {}),
        "blowouts-21": ({"learn": halve_beyond(21)}, {}),
        "blowouts-21-fit-5": ({"learn": halve_beyond(21)}, {"window": 5}),
    }, "cfb": {
        "blowouts-14": ({"learn": halve_beyond(14)}, {}),
        "blowouts-21": ({"learn": halve_beyond(21)}, {}),
        "blowouts-28": ({"learn": halve_beyond(28)}, {}),
        "blowouts-35": ({"learn": halve_beyond(35)}, {}),
        "blowouts-cap-28": ({"learn": lambda g: g["margin"].clip(-28, 28)}, {}),
        "independents-together": ({"conferences": lambda team, own: "Independents" if own == team else own}, {}),
        "no-conferences": ({"conferences": lambda team, own: "all"}, {}),
        "home-in-league": ({}, {"extra": lambda g, r: g["at_home"] * (g["home_conference"] == g["away_conference"])}),
        "bye": ({}, {"extra": lambda g, r: (lambda h, a: h - a)(*bye(g))}),
        "football-less-noise": s(noise=settings.noise * 0.85), "football-more-noise": s(noise=settings.noise * 1.15),
        "newcomer-less": s(newcomer=settings.newcomer / 2), "newcomer-more": s(newcomer=settings.newcomer * 2),
    }, "nhl": {
        # What to learn from a result: goals, shots on goal, or a blend
        **{f"shots-{name}": ({"learn": lambda g, size=size: W["data"].learned(g, size)}, {}) for name, size in
           (("none", 0), ("fifth", 0.2), ("more", 0.6), ("most", 0.8), ("only", 1))},
        "overtime-half": ({"learn": overtime(0.5)}, {}),
        "overtime-tie": ({"learn": overtime(0)}, {}),
        # Tired legs
        "no-tired": s(tired=0),
        "less-tired": s(tired=0.15),
        "more-tired": s(tired=0.45),
        "rest-advantage": ({}, {"extra": lambda g, r: (lambda h, a: (h.clip(upper=4) - a.clip(upper=4)) / 4)(*rest(g))}),
        "third-game-in-four-nights": ({}, {"extra": lambda g, r: (lambda h, a: h - a)(*busy(g))}),
        "playoff-home": ({}, {"extra": lambda g, r: g["at_home"] * g["postseason"]}),
        "late-season": ({}, {"extra": lambda g, r: r["gap"] * (~g["postseason"] & g["date"].floordiv(100).mod(100).isin([3, 4]))}),
        "fit-6-seasons": ({}, {"window": 6}),
        # Basic settings, in goals. The shared ones below are in points, which are far too big here
        "goals-less-noise": s(noise=2.5), "goals-more-noise": s(noise=3.5),
        "goals-less-home": s(home=0.05), "goals-more-home": s(home=0.25),
    }}[league]
    skip = set()
    if league == "nhl":  # too big, or no use, when a game is worth two or three goals
        skip = {"less-noise", "more-noise", "less-home", "more-home", "recent-noise-and-blowouts", "noise-recent",
                 "blowouts-12", "blowouts-18", "blowouts-25", "margin-per-point", "league-shock", "same-home-edge"}
    if league == "cfb":  # its noise is set by how wide the ranges should be, not by how far results land
        skip = {"noise-recent", "recent-noise-and-blowouts", "less-noise", "more-noise"}
    shared = {
        "recent-noise-and-blowouts": ({"noise": recent_noise, "learn": halve_beyond(25)}, {}),
        # How sure we are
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
        # What to learn from a result
        "blowouts-12": ({"learn": halve_beyond(12)}, {}),
        "blowouts-18": ({"learn": halve_beyond(18)}, {}),
        "blowouts-25": ({"learn": halve_beyond(25)}, {}),
        "margin-per-point": ({"learn": lambda g: g["margin"] * ((g["home_points"] + g["away_points"]).mean() / (g["home_points"] + g["away_points"])) ** 0.5}, {}),
        # Turning ratings into a probability
        "fit-3-seasons": ({}, {"window": 3}),
        "fit-5-seasons": ({}, {"window": 5}),
        "fit-10-seasons": ({}, {"window": 10}),
        "fit-all-seasons": ({}, {"window": 20}),
        "favorites-curve": ({}, {"extra": lambda g, r: r["gap"] * r["gap"].abs() / (r["noise"] + r["variance"])}),
        "postseason": ({}, {"extra": lambda g, r: g["postseason"] * r["gap"] / 10}),
        "rest-days": ({}, {"extra": lambda g, r: (lambda h, a: (h - a) / 7)(*rest(g))}),
        # The basic settings
        "less-summer": s(summer=settings.summer * 0.75), "more-summer": s(summer=settings.summer * 1.25),
        "less-kept": s(keep=settings.keep - 0.05), "more-kept": s(keep=settings.keep + 0.05),
        "less-drift": s(drift=settings.drift / 2), "more-drift": s(drift=settings.drift * 2),
        "less-noise": s(noise=settings.noise - 5), "more-noise": s(noise=settings.noise + 5),
        "less-home": s(home=settings.home - 0.5), "more-home": s(home=settings.home + 0.5),
    }
    return only | {name: idea for name, idea in shared.items() if name not in skip}


def rate(settings=None, rosters=None, points=None, learn=None, noise=None, early=1, league=0, deadline=0, news=None, conferences=None):
    """Expected margin, its variance, and the noise for every game, from earlier results.

    rosters: another measure of a player's quality. points: more preseason points
    for each team. learn: the margin to learn from. noise: each game's noise.
    early: how much faster teams change in the first 45 days. league: variance a
    conference shares each summer. deadline: variance each team gains in
    mid-February, when trades stop. news: other options for the NFL's Players, or
    a function that returns each side's news. conferences: a team's conference,
    from the team and the one we use.
    """
    settings = settings or W["settings"]
    games, ratings, rows = W["games"], Ratings(settings), []
    if callable(news):
        games = games.assign(**news(games))
    elif news is not None:
        games = games.assign(**W["data"].load(range(W["data"].FIRST_SEASON, max(W["seasons"]) + 1), **news)[0][["home_news", "away_news"]])
    extra_news = player_news(games, settings)
    learned = (games.get("learn", games["margin"]) if learn is None else learn(games)) - extra_news
    noises = pd.Series(settings.noise, games.index) if noise is None else noise(games)
    facts = W["rosters"] if rosters is None else read_rosters(rosters)
    for (season, day), today in games.groupby(["season", "day"], sort=True):
        if season != ratings.season:
            known = set(ratings.index)
            listed = W["conferences"][season]
            if conferences:
                listed = {team: conferences(team, own) for team, own in listed.items()}
            ratings.start_season(season, listed, facts.get(season, {}))
            opening, traded = day, False
            if points and known:
                for team, more in points(season, known).items():
                    ratings.rating[ratings.index[team]] += more
            if league:
                names = np.array([W["conferences"][season][t] for t in ratings.index])
                ratings.spread += league * (names[:, None] == names)
        if ratings.day is not None and day - opening < 45:
            ratings.spread[np.diag_indices(len(ratings.rating))] += settings.drift * (early - 1) * (day - ratings.day)
        if deadline and not traded and today["date"].iloc[0] % 10000 // 100 == 2 and today["date"].iloc[0] % 100 >= 10:
            ratings.spread[np.diag_indices(len(ratings.rating))] += deadline
            traded = True
        ratings.move_to(day)
        today = list(zip(today.index, today["home"], today["away"], today["at_home"]))
        for i, home, away, at_home in today:
            gap, variance = ratings.compare(home, away)
            rows.append((i, gap + ratings.edge(home, away, at_home) + extra_news[i], variance, noises[i]))
        for i, home, away, at_home in today:
            ratings.settings = replace(settings, noise=noises[i])
            ratings.update(home, away, at_home, learned[i])
        ratings.settings = settings
    return pd.DataFrame(rows, columns=["game", "gap", "variance", "noise"]).set_index("game").loc[games.index]


def predict(rated, window=None, extra=None):
    """Fit the weights on earlier seasons only, then predict each season. `extra` adds one input."""
    games, window = W["games"], window or W["window"]
    scale = np.sqrt(rated["noise"] + rated["variance"])
    x = np.column_stack([games["at_home"] / scale, rated["gap"] / scale, *([extra(games, rated)] if extra else [])])
    p = pd.Series(np.nan, games.index)
    for season in W["seasons"]:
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
    return {s: W["data"].rosters(s, W["conferences"][s], quality) for s in range(W["data"].FIRST_SEASON + 1, max(W["seasons"]) + 1)}


def _new_players(season):
    """Each team's players with no college minutes last season."""
    minutes = json.loads((W["data"].RAW / f"{season - 1}-minutes.json").read_text())
    played = {row["athleteId"] for row in minutes if row["minutes"]}
    listed = json.loads((W["data"].RAW / f"{season}-rosters.json").read_text())
    return {t["teamId"]: {p["id"] for p in t["players"]} - played for t in listed if t["players"]}


def _against_average(values, known):
    values = {team: value for team, value in values.items() if team in known}
    usual = np.mean(list(values.values())) if values else 0
    return {team: value - usual for team, value in values.items()}


def recruits(worth):
    """Points for each 0.1 of a new player's recruiting rating above 0.87, a typical rated recruit."""

    def points(season, known):
        path = W["data"].RAW / f"{season}-recruits.json"
        if not path.exists():
            path.write_text(json.dumps(W["data"]._get("recruiting/players", year=season - 1)))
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


def overtime(size):
    """Hockey only. Count a win in overtime or a shootout as this many goals."""

    def learn(games):
        extra = games["periods"] > 3
        return W["data"].learned(games.assign(margin=games["margin"].where(~extra, size * np.sign(games["margin"]))))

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


def busy(games):
    """Whether each side is playing its third game in four nights."""
    sides = _sides(games, 0)
    third = (sides["day"] - sides.groupby(["season", "team"])["day"].shift(2) <= 3).astype(float)
    return tuple(third[sides["side"] == s].loc[games.index] for s in ("home", "away"))


def bye(games):
    """Whether each side had last week off."""
    sides = _sides(games, 0)
    off = sides.groupby(["season", "team"])["day"].diff().between(12, 20).astype(float)
    return tuple(off[sides["side"] == s].loc[games.index] for s in ("home", "away"))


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
    rating, prediction = ideas(W["league"], W["settings"])[name]
    rated = rate(**rating) if rating else W["now"]
    table = W["games"].assign(new=predict(rated, **prediction), old=W["p"])
    table = table[table["season"].isin(W["seasons"])]
    gain = log_loss(table["old"], table["home_win"]) - log_loss(table["new"], table["home_win"])
    better = int((gain.groupby(table["season"]).mean() > 0).sum())
    margin = (margin_loss(W["now"]) - margin_loss(rated))[table.index].mean()

    def show(games):
        found = compare(games, "new", "old")
        gain, (low, high) = found["log_loss_gain"] * 1000, (1000 * x for x in found["interval_95"])
        return f"{gain:+.2f} ({low:+.2f} to {high:+.2f})"

    return f"| `{name}` | {show(table)} | {show(table[table['season'] > max(W['seasons']) - 3])} | {better} of {len(W['seasons'])} | {margin * 1000:+.2f} |"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("league", choices=["cbb", "cfb", "nba", "nfl", "nhl"])
    parser.add_argument("names", nargs="*")
    parser.add_argument("--on", help="the model to start from. The primary one if you leave this out")
    args = parser.parse_args()

    data, about = parts(args.league)
    args.on = args.on or primary(args.league)
    settings, seasons = about.SETTINGS[args.on], about.PRACTICE_SEASONS
    W.update(league=args.league, data=data, seasons=seasons, window=about.FIT_SEASONS)
    names = [n for n in ideas(args.league, settings) if not args.names or n.startswith(tuple(args.names))]
    games, conferences, rosters = data.load(range(data.FIRST_SEASON, max(seasons) + 1))
    W.update(settings=settings, games=games, conferences=conferences, rosters=rosters)
    W["now"] = rate()
    W["p"] = predict(W["now"])
    tested = games["season"].isin(seasons)
    loss = log_loss(W["p"][tested], games.loc[tested, "home_win"]).mean()
    print(f"{args.on}: log loss {loss:.5f} on {int(tested.sum()):,} games.\n")
    print("| Idea | Gain | Gain, last 3 seasons | Seasons better | Margin gain |\n|---|---|---|---|---|", flush=True)
    with Pool() as pool:
        for row in pool.imap(run, names):
            print(row, flush=True)


if __name__ == "__main__":
    main()
