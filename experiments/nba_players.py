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


class Players:
    """Walks through past games in order. At any point it knows only what came before.

    spare: how good a spare player is, against an average one.
    prior: a new player counts as this many minutes of a spare player.
    memory: how much each game's stats still count one game later. recent: the same, for usual minutes.
    refresh: learn skill and usual minutes only once this many days have passed since
    the last time, as if we bought the stats that rarely. "season" means each summer.
    """

    def __init__(self, seasons, spare=0.7, prior=400, memory=0.995, recent=0.9, refresh=0):
        self.spare, self.prior, self.memory, self.recent, self.refresh = spare, prior, memory, recent, refresh
        self.score, self.played, self.often = defaultdict(float), defaultdict(float), {}
        self.waiting, self.bought = [], None
        self.box, self.usual = defaultdict(list), {}
        for season in sorted(seasons):
            table = read(season)
            self.usual[season] = table["score"].sum() / table["min"].sum()
            for game, team, player, played, score in table[["game", "team", "player", "min", "score"]].itertuples(index=False):
                self.box[game, team].append((player, played, score))

    def skill(self, player):
        """How much better than a spare player, where an average player is 1 - spare."""
        return (self.score[player] + self.prior * self.spare) / (self.played[player] + self.prior) - self.spare

    def on_court(self, game, team):
        return [row for row in self.box.get((game, team), ()) if row[1] > 0]

    def days(self, games):
        """Each day's games, as (index, id, home, away), before anything is learned from them."""
        for (season, day), today in games.groupby(["season", "day"], sort=True):
            due = self.bought is None or (
                season != self.bought[0] if self.refresh == "season" else day - self.bought[1] >= self.refresh)
            if due:
                self.catch_up()
                self.bought = season, day
            today = list(zip(today.index, today["id"], today["home"], today["away"]))
            yield season, today
            average = self.usual[max(season - 1, min(self.usual))]  # last season's, except in the very first
            for _, game, home, away in today:
                self.waiting += [(p, m, s / average) for team in (home, away) for p, m, s in self.on_court(game, team)]

    def catch_up(self):
        for p, m, s in self.waiting:
            self.score[p] = self.memory * self.score[p] + s
            self.played[p] = self.memory * self.played[p] + m
            self.often[p] = self.recent * self.often.get(p, m) + (1 - self.recent) * m
        self.waiting = []


def news(games, who="played", worth=0.15, rotation=10, **options):
    """Points each side's lineup is worth above spare players, before every game.

    Skill and usual minutes come only from earlier days. Who is in the lineup:

    who: "played" uses the players who got into this game. That is HINDSIGHT.
    "listed" adds those who dressed and sat, so it is nearer what is public by
    tip-off, though not the night before. 1 uses whoever played the team's last
    game, which needs no hindsight. 3 uses anyone from its last three.
    worth: points for each minute of a player twice as good as average, over an average one.
    rotation: ignore players who usually play less. Benches empty in blowouts, so
    seeing deep reserves would leak the result.
    """
    players, lineups, rows = Players(games["season"].unique(), **options), defaultdict(list), {}

    def lineup(game, team):
        if isinstance(who, int):
            names = {p for past in lineups[team][-who:] for p in past}
        else:
            names = {p for p, m, _ in players.box.get((game, team), ()) if m > 0 or who == "listed"}
        known = [(players.often[p], players.skill(p)) for p in names if p in players.often and players.often[p] >= rotation]
        total = sum(m for m, _ in known)
        # Teammates cover for a missing player, up to a point. Spare players take the rest.
        return worth * min(COURT / total, 1.2) * sum(m * v for m, v in known) if total else 0.0

    for _, today in players.days(games):
        for i, game, home, away in today:
            rows[i] = lineup(game, home), lineup(game, away)
        for _, game, home, away in today:
            for team in (home, away):
                if on_court := players.on_court(game, team):
                    lineups[team].append([p for p, _, _ in on_court])
    return pd.DataFrame.from_dict(rows, orient="index", columns=["home_news", "away_news"]).loc[games.index]


def absences(games, worth=0.10, within=10, back=0, rotation=20, cover=0.0, **options):
    """Points each side loses to regulars who did not play, as if someone had told us who was out. HINDSIGHT.

    A regular has played for this team this season and usually plays `rotation` minutes.
    within: count him only if he has missed fewer than this many of the team's games so
    far, because the team's rating adjusts to longer absences by itself.
    cover: how much better than a spare player his replacement is. Losing anyone worse costs nothing.
    back: add points for a regular who returns after missing at least this many games.
    """
    players, seen, count, rows = Players(games["season"].unique(), **options), {}, defaultdict(int), {}

    def points(game, team, season):
        here = {p for p, _, _ in players.on_court(game, team)}
        if not here:
            return 0.0
        total = 0.0
        for p, last in seen.get((season, team), {}).items():
            missed = count[season, team] - last
            if current.get(p) != team or players.often.get(p, 0) < rotation:
                continue
            value = worth * players.often[p] * max(players.skill(p) - cover, 0)
            if p not in here and missed < within:
                total -= value
            elif p in here and back and missed >= back:
                total += value
        return total

    current = {}
    for season, today in players.days(games):
        for i, game, home, away in today:
            rows[i] = points(game, home, season), points(game, away, season)
        for _, game, home, away in today:
            for team in (home, away):
                if on_court := players.on_court(game, team):
                    count[season, team] += 1
                    for p, _, _ in on_court:
                        seen.setdefault((season, team), {})[p] = count[season, team]
                        current[p] = team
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
