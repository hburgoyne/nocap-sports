"""What knowing the NBA's players is worth: the experiments behind nocap/nba/players.py.

    python experiments/nba_players.py 2003 2022   # download player stats and check they are complete

Needs a BALLDONTLIE plan with player stats. Prints totals only, never the data.
"""

import argparse
from collections import defaultdict

import pandas as pd

from nocap.nba import data
from nocap.nba.predictor import ADJUSTED
from nocap.nba.players import REGULAR, WORTH, Players, download, read, worth as points_lost

COURT = 240  # minutes a team plays in a game without overtime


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


def absences(games, worth=WORTH, within=ADJUSTED, back=0, rotation=REGULAR, cover=0.0, **options):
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
            if current.get(p) != team:
                continue
            value = points_lost(players.often.get(p, 0), players.skill(p) - cover, worth, rotation)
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
