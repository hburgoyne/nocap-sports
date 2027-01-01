"""What a team's quarterback and missing players are worth, in points, before each game."""

from collections import defaultdict

import pandas as pd

SIDES = {
    "offense_pct": "T G C OL OT OG LT RT LG RG WR TE RB FB HB",
    "defense_pct": "DE DT NT DL LB OLB ILB MLB CB S FS SS DB SAF",
}
SIDE = {position: side for side, positions in SIDES.items() for position in positions.split()}  # quarterbacks are counted apart
RESERVE_FROM = 2016  # before this, over half of the players marked as on reserve in fact played


class Players:
    """Walks through past games in order. At any point it knows only what came before.

    table: reads one kind of file for some seasons. See data.py.
    per_play: points a team gains for each point a quarterback adds per play.
    prior, unknown: a new quarterback counts as `prior` plays worth `unknown` each.
    missing: points lost for a missing player who usually plays every snap.
    starter: "named" uses who started, which is public before kickoff. "last" uses
    whoever started the game before. "report" does too, unless he is ruled out.
    """

    def __init__(self, table, seasons, per_play=30.0, prior=250, unknown=-0.08, missing=0.5, starter="named",
                 reserve=True, memory=0.8):
        self.per_play, self.prior, self.unknown, self.missing = per_play, prior, unknown, missing
        self.starter, self.memory = starter, memory
        self.plays, self.added = defaultdict(float), defaultdict(float)  # each quarterback's career so far
        self.share, self.seen, self.names = {}, {}, {}  # share of his side's snaps, and the day he last played
        self.last_starter = {}

        passing = table("stats", seasons, ["player_id", "position", "week", "team", "attempts", "sacks_suffered",
                                           "carries", "passing_epa", "rushing_epa"])
        passing = passing[(passing["position"] == "QB") | (passing["attempts"] >= 5)].fillna(0)
        passing["plays"] = passing["attempts"] + passing["sacks_suffered"] + passing["carries"]
        passing["added"] = passing["passing_epa"] + passing["rushing_epa"]
        passing = passing[passing["plays"] > 0]
        yearly = passing.groupby("season")[["added", "plays"]].sum()
        self.usual = (yearly["added"] / yearly["plays"]).to_dict()  # points per play, across the league
        self.threw = _by_game(passing, ["player_id", "plays", "added"])

        rosters = table("rosters", seasons, ["week", "team", "gsis_id", "pfr_id", "status"])
        ids = rosters.dropna(subset=["pfr_id", "gsis_id"]).drop_duplicates("pfr_id").set_index("pfr_id")["gsis_id"]
        snaps = table("snaps", seasons, ["week", "team", "player", "pfr_player_id", "position", "offense_pct", "defense_pct"])
        snaps = snaps.assign(id=snaps["pfr_player_id"].map(ids), side=snaps["position"].map(SIDE)).dropna(subset=["id", "side"])
        snaps["share"] = snaps["offense_pct"].where(snaps["side"] == "offense_pct", snaps["defense_pct"])
        self.snaps = _by_game(snaps, ["id", "player", "share"])

        report = table("injuries", seasons, ["week", "team", "gsis_id", "report_status"]).dropna(subset=["report_status"])
        self.reported = set(zip(report["season"], report["week"], report["team"]))
        self.out = _by_game(report[report["report_status"].isin(["Out", "Doubtful"])], ["gsis_id"])
        on_reserve = rosters[(rosters["status"] == "RES") & (rosters["season"] >= RESERVE_FROM) & reserve]
        self.reserve = _by_game(on_reserve.dropna(subset=["gsis_id"]), ["gsis_id"])
        # Each team's own, because a team has no roster in its week off, and some are published before others.
        self.latest_roster = rosters[rosters["season"] == max(seasons)].groupby("team")["week"].max().to_dict()

    def quarterback(self, player):
        """Points his team gains, against an average quarterback, from his plays so far."""
        value = (self.added[player] + self.prior * self.unknown) / (self.plays[player] + self.prior)
        return self.per_play * value

    def absent(self, out, day):
        """The missing players who played in the last year, and the share of snaps each usually plays."""
        return {p: self.share[p] for p in out if p in self.share and day - self.seen[p] < 330}

    def history(self, games):
        """Each side's points of news before every game, learning from each game after it."""
        rows = []
        for g in games.itertuples():
            row = []
            for team, started in ((g.home, g.homeQuarterbackId), (g.away, g.awayQuarterbackId)):
                key = (g.season, g.week, team)
                ruled_out = {p for (p,) in self.out.get(key, ())}
                who = started if self.starter == "named" else self.last_starter.get(team)
                if self.starter == "report" and who in ruled_out:
                    who = None
                gone = ruled_out | {p for (p,) in self.reserve.get(key, ())}
                row.append(self.quarterback(who) - self.missing * sum(self.absent(gone, g.day).values()))
            rows.append(row)
            for team, started in ((g.home, g.homeQuarterbackId), (g.away, g.awayQuarterbackId)):
                self._learn((g.season, g.week, team), g.day)
                self.last_starter[team] = started
        self.day = games["day"].max()
        return pd.DataFrame(rows, columns=["home_news", "away_news"], index=games.index)

    def _learn(self, key, day):
        usual = self.usual[max(key[0] - 1, min(self.usual))]  # last season's, except in the very first
        for player, plays, added in self.threw.get(key, ()):
            self.plays[player] += plays
            self.added[player] += added - plays * usual
        for player, name, share in self.snaps.get(key, ()):
            before = self.share.get(player, share)
            self.share[player] = self.memory * before + (1 - self.memory) * share
            self.seen[player], self.names[player] = day, name

    def today(self, team, season, week, depth_chart):
        """The same news for a team's next game, with the names behind it."""
        ruled_out = {p for (p,) in self.out.get((season, week, team), ())}
        gone = ruled_out | {p for (p,) in self.reserve.get((season, self.latest_roster.get(team), team), ())}
        choices = [(p, name) for p, name in depth_chart.get(team, ()) if p not in gone] or [(None, None)]
        absent = self.absent(gone, self.day)
        missing = -self.missing * sum(absent.values())
        return {
            "news": round(self.quarterback(choices[0][0]) + missing, 2),
            "quarterback": choices[0][1],
            "quarterbacks": {name: round(self.quarterback(p), 2) for p, name in depth_chart.get(team, ())},
            "quarterbacks_out": [name for p, name in depth_chart.get(team, ()) if p in gone],
            "missing_points": round(missing, 2),
            "missing": [self.names[p] for p in sorted(absent, key=absent.get, reverse=True) if absent[p] >= 0.5],
            "injury_report": (season, week, team) in self.reported,
        }


def _by_game(table, columns):
    """{(season, week, team): [a row of `columns` for each player]}"""
    found = defaultdict(list)
    for season, week, team, *row in table[["season", "week", "team", *columns]].itertuples(index=False):
        found[season, week, team].append(tuple(row))
    return found
