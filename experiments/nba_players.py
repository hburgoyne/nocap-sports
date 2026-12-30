"""What the players in each NBA lineup are worth, in points. An experiment: no live model uses it.

    python experiments/nba_players.py 2003 2022   # download player stats and check they are complete

Needs a BALLDONTLIE plan with player stats. Prints totals only, never the data.
"""

import argparse
import json
from collections import defaultdict

import pandas as pd

from nocap import balldontlie
from nocap.nba import data

COUNTS = ["pts", "fgm", "fga", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "turnover", "pf"]
COURT = 240  # minutes a team plays in a game without overtime


def download(seasons):
    """Fetch any season of player stats that is not already saved on this machine."""
    data.RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = data.RAW / f"{season}-stats.json"
        if not path.exists():
            rows = [r for r in balldontlie.fetch_season("v1/stats", season - 1) if r.get("player") and r.get("team")]
            path.write_text(json.dumps([  # everything but the details of the game, team, and player, which repeat
                {k: v["id"] if isinstance(v, dict) else v for k, v in r.items()} for r in rows
            ], separators=(",", ":")))
    # Names, positions, heights, and draft years. The injury list is only today's.
    for name, source in (("players", "v1/players"), ("injuries-today", "v1/player_injuries")):
        path = data.RAW / f"{name}.json"
        if not path.exists():
            path.write_text(json.dumps(balldontlie.fetch_all(source)))


def minutes(played):
    """The source writes minutes as "35", as "21:35", or not at all."""
    whole, _, seconds = str(played or 0).partition(":")
    return float(whole or 0) + float(seconds or 0) / 60


def read(season):
    """One row per player per game. From 1997 the source also lists players who dressed but did not play."""
    rows = json.loads((data.RAW / f"{season}-stats.json").read_text())
    table = pd.DataFrame(rows)[["game", "team", "player", "min", *COUNTS]].drop_duplicates(["game", "player"])
    table["min"] = table["min"].map(minutes)
    table[COUNTS] = table[COUNTS].fillna(0).astype(float)
    # Hollinger's Game Score, a published summary of a box score.
    table["score"] = (
        table["pts"] + 0.4 * table["fgm"] - 0.7 * table["fga"] - 0.4 * (table["fta"] - table["ftm"]) + 0.7 * table["oreb"]
        + 0.3 * table["dreb"] + table["stl"] + 0.7 * table["ast"] + 0.7 * table["blk"] - 0.4 * table["pf"] - table["turnover"]
    )
    return table


def news(games, who="played", worth=0.15, spare=0.7, prior=400, memory=0.995, rotation=10, recent=0.9, refresh=0):
    """Points each side's lineup is worth above spare players, before every game.

    Skill and usual minutes come only from earlier days. Who is in the lineup:

    who: "played" uses the players who got into this game. That is HINDSIGHT.
    "listed" adds those who dressed and sat, so it is nearer what is public by
    tip-off, though not the night before. 1 uses whoever played the team's last
    game, which needs no hindsight. 3 uses anyone from its last three.
    worth: points for each minute of a player twice as good as average, over an average one.
    spare: how good a spare player is, against an average one.
    prior: a new player counts as this many minutes of a spare player.
    memory: how much each game's stats still count one game later. recent: the same, for usual minutes.
    rotation: ignore players who usually play less. Benches empty in blowouts, so
    seeing deep reserves would leak the result.
    refresh: learn skill and usual minutes only once this many days have passed since
    the last time, as if we bought the stats that rarely. "season" means each summer.
    """
    box, usual = {}, {}
    for season in sorted(games["season"].unique()):
        table = read(season)
        usual[season] = table["score"].sum() / table["min"].sum()
        for game, team, player, played, score in table[["game", "team", "player", "min", "score"]].itertuples(index=False):
            box.setdefault((game, team), []).append((player, played, score))
    score, played, often, lineups = defaultdict(float), defaultdict(float), {}, defaultdict(list)

    def lineup(game, team):
        if isinstance(who, int):
            names = {p for past in lineups[team][-who:] for p in past}
        else:
            names = {p for p, m, _ in box.get((game, team), ()) if m > 0 or who == "listed"}
        known = [(often[p], (score[p] + prior * spare) / (played[p] + prior) - spare) for p in names if p in often and often[p] >= rotation]
        total = sum(m for m, _ in known)
        # Teammates cover for a missing player, up to a point. Spare players take the rest.
        return worth * min(COURT / total, 1.2) * sum(m * v for m, v in known) if total else 0.0

    rows, waiting, bought = {}, [], None
    for (season, day), today in games.groupby(["season", "day"], sort=True):
        average = usual[max(season - 1, min(usual))]  # last season's, except in the very first
        if bought is None or (season != bought[0] if refresh == "season" else day - bought[1] >= refresh):
            for p, m, s in waiting:
                score[p] = memory * score[p] + s
                played[p] = memory * played[p] + m
                often[p] = recent * often.get(p, m) + (1 - recent) * m
            waiting, bought = [], (season, day)
        today = list(zip(today.index, today["id"], today["home"], today["away"]))
        for i, game, home, away in today:
            rows[i] = lineup(game, home), lineup(game, away)
        for _, game, home, away in today:
            for team in (home, away):
                on_court = [row for row in box.get((game, team), ()) if row[1] > 0]
                waiting += [(p, m, s / average) for p, m, s in on_court]
                if on_court:
                    lineups[team].append([p for p, _, _ in on_court])
    return pd.DataFrame.from_dict(rows, orient="index", columns=["home_news", "away_news"]).loc[games.index]


def check(seasons):
    """How complete each season is, against the final scores."""
    print("| Season | Games | With both teams' stats | Points match the score | Minutes add up | Players a team |\n|---|---|---|---|---|---|")
    for season in seasons:
        games, _, _ = data.load([season])
        sides = pd.concat([games[["id", s, f"{s}_points"]].set_axis(["game", "team", "final"], axis=1) for s in ("home", "away")])
        box = read(season)
        teams = box[box["min"] > 0].groupby(["game", "team"]).agg(pts=("pts", "sum"), min=("min", "sum"), players=("player", "size"))
        sides = sides.merge(teams, on=["game", "team"], how="left")
        both = sides.groupby("game")["pts"].count().eq(2).mean()
        print(f"| {season} | {len(games):,} | {both:.1%} | {(sides['pts'] == sides['final']).mean():.1%} "
              f"| {(sides['min'] >= COURT - 5).mean():.1%} | {sides['players'].mean():.1f} |", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("first", type=int)
    parser.add_argument("last", type=int)
    args = parser.parse_args()
    seasons = range(args.first, args.last + 1)
    download(seasons)
    check(seasons)
