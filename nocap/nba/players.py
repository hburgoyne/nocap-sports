"""What each NBA player is worth to his team, in points, from box scores.

Box scores need a BALLDONTLIE plan with player stats, so they are not read every
day. scripts/player_worth.py turns them into players.json, which the live model uses
when an agent says who is out. experiments/nba.md has the tests behind the settings.
"""

import json
from collections import defaultdict

import pandas as pd

from nocap import balldontlie
from nocap.nba import data

COUNTS = ["pts", "fgm", "fga", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "turnover", "pf"]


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


WORTH = 0.075  # points for each minute of a player twice as good as average, over an average one
REGULAR = 20  # usual minutes. Losing anyone who plays less costs nothing we could measure


def worth(minutes, skill, each=WORTH, regular=REGULAR):
    """Points a team loses without a player."""
    return each * minutes * max(skill, 0) if minutes >= regular else 0.0


def table(games, names, teams):
    """Every player seen in the last year: his latest team, his worth, and how many of its games he has missed in a row."""
    players, latest = Players(games["season"].unique()), {}
    for _, today in players.days(games):
        for i, game, home, away in today:
            for team in (home, away):
                latest |= {p: (team, i) for p, _, _ in players.on_court(game, team)}
    players.catch_up()
    rows = []
    for p, (team, i) in latest.items():
        if p not in names or games["day"].max() - games.loc[i, "day"] > 330:
            continue
        since = games.loc[i + 1:]
        since = since[(since["home"] == team) | (since["away"] == team)]
        rows.append({
            "name": names[p], "team": teams[team], "minutes": round(players.often[p], 1),
            "points": round(worth(players.often[p], players.skill(p)), 2),
            "missed": int((since["season"] == games["season"].max()).sum()),
        })
    return sorted(rows, key=lambda row: (row["team"], -row["points"], row["name"]))
