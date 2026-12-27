"""Rerun any college basketball experiment. The log, cbb.md, says what each one found.

    python experiments/cbb.py                 # every idea
    python experiments/cbb.py transfers rest  # ideas whose names start with these words

Each idea changes one thing, then predicts 2010-2023 walk-forward. Seasons after
2023 are never loaded here: they are kept to check a finished model once.
Needs CBBD_API_KEY.
"""

import os
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # one process per idea is faster

import json
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from backtest_cbb import load  # noqa: E402

from nocap.cbb import data  # noqa: E402
from nocap.cbb.ratings import Ratings, Settings  # noqa: E402
from nocap.scoring import compare, log_loss  # noqa: E402
from nocap.stats import expit, fit_logistic  # noqa: E402

SEASONS = range(2010, 2024)
BASE = Settings()
W = {}  # filled once, then shared with every process


# ---------- facts about each roster, known before a season ----------

def rosters(season):
    """For each team: what came back, what arrived, and how good those players were."""
    minutes = json.loads((data.RAW / f"{season - 1}-minutes.json").read_text())
    teams = W["conferences"][season]
    listed = {t["teamId"]: t["players"] for t in json.loads((data.RAW / f"{season}-rosters.json").read_text())}
    recruits = {}
    path = data.RAW / f"{season}-recruits.json"
    if path.exists():
        recruits = {r["athleteId"]: r["rating"] for r in json.loads(path.read_text()) if r.get("athleteId") and r.get("rating")}
    total, net, was = {}, {}, {}
    for row in minutes:
        played, team = row["minutes"] or 0, row["teamId"]
        if not played:
            continue
        quality = np.array([
            np.clip(row.get("netRating") or 0, -40, 40),
            np.clip(((row.get("winShares") or {}).get("totalPer40") or 0) * 100, -40, 40),
            np.clip((row.get("PORPAG") or 0) * 5, -40, 40),
        ])
        total[team] = total.get(team, 0) + played
        net[team] = net.get(team, 0) + played * quality
        if played > was.get(row["athleteId"], (0,))[0]:
            was[row["athleteId"]] = (played, team, quality)
    if np.median([len(listed.get(t, ())) for t in teams]) < 8:
        return {}  # 2013: the source has almost no rosters
    full = np.median([total[t] for t in teams if t in total])
    facts = {}
    for team in teams:
        if not listed.get(team) or not total.get(team):
            continue
        f = facts[team] = {"back": 0, "arrived": 0, "from": [], "skill_back": np.zeros(3), "skill_new": np.zeros(3), "recruits": 0, "unknown": 0}
        for player in listed[team]:
            if player["id"] not in was:
                f["recruits"] += max(recruits.get(player["id"], 0) - 0.87, 0) * 10
                f["unknown"] += 1
                continue
            played, old, quality = was[player["id"]]
            better = played / full * (quality - net[old] / total[old])  # than his teammates
            if old == team:
                f["back"] += played / total[team]
                f["skill_back"] += better
            else:
                f["arrived"] += played / full
                f["from"].append((old, played / full))
                f["skill_new"] += better
    return facts


def roster_points(back=9, arrived=5.5, origin=0.4, skill_back=0.4, skill_new=0.3, recruits=0, unknown=0, measure=0):
    """Preseason points from roster facts, each measured against that season's average team."""
    def points(season, before):
        facts = W["rosters"].get(season, {})
        rows = {}
        for team, f in facts.items():
            if team in before:
                rows[team] = (back * f["back"] + arrived * f["arrived"] + skill_back * f["skill_back"][measure] + skill_new * f["skill_new"][measure]
                              + recruits * f["recruits"] + unknown * f["unknown"]
                              + origin * sum(share * (before[old] - before[team]) for old, share in f["from"] if old in before))
        usual = np.mean(list(rows.values())) if rows else 0
        return {t: v - usual for t, v in rows.items()}
    return points


# ---------- the current model, with a switch for each idea ----------

def rate(settings=BASE, preseason=None, learn=None, noise=None, early=1, turnover=0, league=0, edge=None):
    """Expected margin, its variance, and the noise for every game, from earlier results.

    preseason: points to add before a season. learn: what margin to learn from.
    noise: each game's noise. early: drift multiplier for the first 45 days.
    turnover: extra summer variance per share of minutes lost. league: variance
    shared by a conference each summer. edge: games of evidence needed to trust
    a team's own home advantage.
    """
    games, ratings, rows = W["games"], Ratings(settings), []
    learned = games["margin"] if learn is None else learn(games)
    noises = pd.Series(settings.noise, games.index) if noise is None else noise(games)
    home_sum, home_count, first = {}, {}, None
    for (season, day), today in games.groupby(["season", "day"], sort=True):
        if season != ratings.season:
            before = dict(zip(ratings.index, ratings.rating))
            ratings.start_season(season, W["conferences"][season], W["returning"].get(season, {}))
            n = len(ratings.rating)
            if preseason and before:
                for team, points in preseason(season, before).items():
                    ratings.rating[ratings.index[team]] += points
            if turnover:
                back = W["returning"].get(season, {})
                usual = np.mean(list(back.values())) if back else 0
                for team, i in ratings.index.items():
                    ratings.spread[i, i] += max(turnover * (usual - back.get(team, usual)), -settings.summer / 2)
            if league:
                names = np.array([W["conferences"][season][t] for t in ratings.index])
                ratings.spread += league * (names[:, None] == names)
            home_sum = {t: v * 0.8 for t, v in home_sum.items()}
            home_count = {t: v * 0.8 for t, v in home_count.items()}
            first = day
        if early != 1 and ratings.day is not None and day - first < 45:
            ratings.spread[np.diag_indices(n)] += settings.drift * (early - 1) * (day - ratings.day)
        ratings.move_to(day)
        today = list(zip(today.index, today["home"], today["away"], today["at_home"], learned[today.index], noises[today.index]))
        extra = {i: home_sum.get(h, 0) / (home_count.get(h, 0) + edge) if edge and at else 0 for i, h, _, at, _, _ in today}
        for i, h, a, _, _, wide in today:
            gap, variance = ratings.compare(h, a)
            rows.append((i, gap + extra[i], variance, wide))
        for i, h, a, at, margin, wide in today:
            if edge and at:
                home_sum[h] = home_sum.get(h, 0) + margin - settings.home - ratings.compare(h, a)[0]
                home_count[h] = home_count.get(h, 0) + 1
            ratings.settings = replace(settings, noise=wide) if noise else settings
            ratings.update(h, a, at, margin - extra[i])
    return pd.DataFrame(rows, columns=["game", "gap", "variance", "noise"]).set_index("game").loc[games.index]


def predict(rated, window=10, extras=None):
    """Fit the weights on earlier seasons only, then predict each season."""
    games = W["games"]
    scale = np.sqrt(rated["noise"] + rated["variance"])
    x = np.column_stack([games["at_home"] / scale, rated["gap"] / scale, *(e(games, rated) for e in extras or [])])
    p = pd.Series(np.nan, games.index)
    for season in SEASONS:
        past = games["season"].between(max(season - window, 2007), season - 1).to_numpy()
        now = (games["season"] == season).to_numpy()
        p[now] = expit(x[now] @ fit_logistic(x[past], games.loc[past, "home_win"]))
    return p


def margin_loss(rated, home=BASE.home):
    games = W["games"]
    variance = rated["noise"] + rated["variance"]
    miss = games["margin"] - home * games["at_home"] - rated["gap"]
    return (np.log(variance) + miss**2 / variance) / 2


# ---------- helpers some ideas need ----------

def rest(games):
    """Days since each side last played, counting anything over a week as a week."""
    sides = pd.concat([games[["season", "day", s]].rename(columns={s: "team"}).assign(side=s) for s in ("home", "away")])
    sides = sides.sort_values("day", kind="stable")
    gap = sides.groupby(["season", "team"])["day"].diff().fillna(7).clip(1, 7)
    return tuple(gap[sides["side"] == s].loc[games.index] for s in ("home", "away"))


def usual_total(games):
    """Points the two teams' earlier games had this season, on average, against the league's."""
    points = games["home_points"] + games["away_points"]
    usual = points.groupby(games["season"]).transform("mean")
    sides = pd.concat([pd.DataFrame({"season": games["season"], "day": games["day"], "team": games[s], "v": points - usual, "side": s})
                       for s in ("home", "away")]).sort_values("day", kind="stable")
    by = sides.groupby(["season", "team"])["v"]
    sides["mean"] = (by.cumsum() - sides["v"]) / (by.cumcount() + 5)
    h, a = (sides.loc[sides["side"] == s, "mean"].loc[games.index] for s in ("home", "away"))
    return 1 + (h + a) / usual


def curve(games, rated):
    return rated["gap"] * rated["gap"].abs() / (rated["noise"] + rated["variance"])


def same_league(games, rated):
    return games["at_home"] * (games["home_conference"] == games["away_conference"])


def soft(limit):
    return lambda g: np.sign(g["margin"]) * np.where(g["margin"].abs() > limit, limit + (g["margin"].abs() - limit) / 2, g["margin"].abs())


def season_noise(games):
    """Average squared miss over the three seasons before, from the current model."""
    now = W["now"]
    miss = (games["margin"] - BASE.home * games["at_home"] - now["gap"]) ** 2 - now["variance"]
    yearly = miss.groupby(games["season"]).mean()
    return games["season"].map({s: yearly.loc[max(s - 3, 2007): s - 1].mean() if s > 2007 else BASE.noise for s in yearly.index})


NO_BACK = replace(BASE, continuity=0.0)
STARTS = {
    "0.1.0": ({}, {}),
    "0.2.0": (dict(settings=NO_BACK, preseason=roster_points(), edge=80, turnover=15), {}),
}


def ideas(settings):
    """name: (rating options, prediction options) to change. `settings` are the starting model's."""
    p = roster_points
    s = lambda **k: dict(settings=replace(settings, **k))  # noqa: E731
    return {
        "same": ({}, {}),
        "home-edge-off": (dict(edge=None), {}),
        "home-edge-50": (dict(edge=50), {}),
        "home-edge-120": (dict(edge=120), {}),
        "home-edge-200": (dict(edge=200), {}),
        "turnover-width-off": (dict(turnover=0), {}),
        "recruits-0.5": (dict(preseason=p(recruits=0.5)), {}),
        "both-home-and-curve": ({}, dict(extras=[same_league, curve])),
        "both-home-and-fit-5": ({}, dict(extras=[same_league], window=5)),
        "summer-10": (s(summer=10), {}),
        "home-edge-65": (dict(edge=65), {}),
        "recruits-1": (dict(preseason=p(recruits=1)), {}),
        "recruits-2": (dict(preseason=p(recruits=2)), {}),
        "recruits-4": (dict(preseason=p(recruits=4)), {}),
        "unknown-players": (dict(preseason=p(unknown=0.3)), {}),
        "skill-off": (dict(preseason=p(skill_back=0, skill_new=0)), {}),
        "skill-back-0.6": (dict(preseason=p(skill_back=0.6)), {}),
        "skill-new-0.5": (dict(preseason=p(skill_new=0.5)), {}),
        "skill-both-0.6": (dict(preseason=p(skill_back=0.6, skill_new=0.6)), {}),
        "skill-win-shares": (dict(preseason=p(measure=1)), {}),
        "skill-porpag": (dict(preseason=p(measure=2)), {}),
        "back-12": (dict(preseason=p(back=12)), {}),
        "arrived-8": (dict(preseason=p(arrived=8)), {}),
        "arrived-3": (dict(preseason=p(arrived=3)), {}),
        "origin-0.6": (dict(preseason=p(origin=0.6)), {}),
        "origin-0.2": (dict(preseason=p(origin=0.2)), {}),
        "summer-9": (s(summer=9), {}),
        "summer-15": (s(summer=15), {}),
        "keep-0.65": (s(keep=0.65), {}),
        "keep-0.75": (s(keep=0.75), {}),
        "keep-0.8": (s(keep=0.8), {}),
        "drift-0.03": (s(drift=0.03), {}),
        "drift-0.04": (s(drift=0.04), {}),
        "noise-110": (s(noise=110), {}),
        "home-3.25": (s(home=3.25), {}),
        "home-3": (s(home=3.0), {}),
        "turnover-width-5": (dict(turnover=5), {}),
        "turnover-width-15": (dict(turnover=15), {}),
        "turnover-width-25": (dict(turnover=25), {}),
        "league-shock-2": (dict(league=2), {}),
        "early-drift-3x": (dict(early=3), {}),
        "blowouts-soft-18": (dict(learn=soft(18)), {}),
        "blowouts-soft-25": (dict(learn=soft(25)), {}),
        "noise-recent": (dict(noise=season_noise), {}),
        "pace-margin": (dict(learn=lambda g: g["margin"] * (138 / (g["home_points"] + g["away_points"])) ** 0.5), {}),
        "fit-5-seasons": ({}, dict(window=5)),
        "favorites-curve": ({}, dict(extras=[curve])),
        "rest-back-to-back": ({}, dict(extras=[lambda g, r: (lambda h, a: (h == 1) * 1.0 - (a == 1))(*rest(g))])),
        "home-by-month": ({}, dict(extras=[lambda g, r: g["at_home"] * (g["date"] // 100 % 100 > 10)])),
        "home-same-league": ({}, dict(extras=[same_league])),
        "postseason-gap": ({}, dict(extras=[lambda g, r: g["postseason"] * r["gap"] / 10])),
    }


def run(name):
    start = W["start"]
    change, prediction = ideas(start.get("settings", BASE))[name]
    rated = rate(**{**start, **change}) if change else W["now"]
    games = W["games"]
    table = games.assign(new=predict(rated, **prediction), now=W["p"])[games["season"].isin(SEASONS)]
    gain = log_loss(table["now"], table["home_win"]) - log_loss(table["new"], table["home_win"])
    points = (margin_loss(W["now"]) - margin_loss(rated))[table.index]
    whole = compare(table, "new", "now")
    late = compare(table[table["season"] >= 2021], "new", "now")
    better = int((gain.groupby(table["season"]).mean() > 0).sum())
    show = lambda c: f"{c['log_loss_gain'] * 1000:+.2f} ({c['interval_95'][0] * 1000:+.2f} to {c['interval_95'][1] * 1000:+.2f})"  # noqa: E731
    return f"| `{name}` | {show(whole)} | {show(late)} | {better}/{len(SEASONS)} | {points.mean() * 1000:+.2f} |"


def prepare(start):
    games, conferences, returning = load(range(data.FIRST_SEASON, max(SEASONS) + 1))
    W.update(games=games, conferences=conferences, returning=returning)
    W["rosters"] = {s: rosters(s) for s in range(data.FIRST_SEASON + 1, max(SEASONS) + 1)}
    W["start"], prediction = STARTS[start]
    W["now"] = rate(**W["start"])
    W["p"] = predict(W["now"], **prediction)


def main(wanted):
    start = wanted.pop(wanted.index("--on") + 1) if "--on" in wanted else "0.1.0"
    prepare(start)
    wanted = [w for w in wanted if w != "--on"]
    names = [n for n in ideas(BASE) if not wanted or n.startswith(tuple(wanted))]
    tested = W["games"]["season"].isin(SEASONS)
    loss = log_loss(W["p"][tested], W["games"].loc[tested, "home_win"]).mean()
    print(f"{int(tested.sum())} games. Starting model's log loss {loss:.5f}. Gains are in thousandths; more is better.")
    print("| Idea | Gain, 2010-2023 | Gain, 2021-2023 | Seasons better | Margin gain |\n|---|---|---|---|---|")
    with Pool() as pool:
        for row in pool.imap(run, names):
            print(row, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
