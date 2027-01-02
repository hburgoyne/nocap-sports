"""Compare our models with closing betting odds, as an outside yardstick. No model uses odds.

    python scripts/odds.py nfl     # or atp, cbb, cfb, mlb, nba, nhl, wta

Prints totals only. The odds for the NFL and college come from the same source as
our games, and the rest from a public study. The bookmaker's margin is removed by
scaling each pair of prices to add up to 100%.
"""

import argparse
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from league import parts

from nocap.catalog import TENNIS, primary, slug
from nocap.engine import backtest, model, schedule
from nocap.scoring import compare, log_loss, score
from nocap.stats import expit, fit_logistic


def implied(price):
    """The chance an American price implies, before removing the bookmaker's margin."""
    price = pd.to_numeric(price, errors="coerce")
    price = price.where(price.abs() >= 100)
    return pd.Series(np.where(price < 0, -price / (100 - price), 100 / (100 + price)), price.index)


def nfl(data, seasons):
    games = data.all_games()
    home, away = implied(games["home_moneyline"]), implied(games["away_moneyline"])
    return pd.DataFrame({
        "date": games["gameday"].str.replace("-", "").astype(int), "home": games["home"], "away": games["away"],
        "closing": home / (home + away),
    })


def lines_file(season):
    from nocap.cbb import data

    path = data.RAW / f"{season}-lines.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data.fetch_season(season, "lines", "gameId")))
    return path


FIRST_CFB_ODDS = 2018  # five seasons before the ones we compare, to fit the blend


def cfb_lines_file(season):
    from nocap.cfb import data

    path = data.RAW / f"{season}-lines.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data.fetch_season(season, "lines")))
    return path


def cfb(data, seasons):
    return average_lines(map(cfb_lines_file, seasons))


def cbb(data, seasons):
    return average_lines(map(lines_file, seasons))


def average_lines(paths):
    """The average over every bookmaker listed for a game."""
    rows = []
    for path in paths:
        for game in json.loads(path.read_text()):
            rows += [{"startDate": game["startDate"], "home": game["homeTeamId"], "away": game["awayTeamId"],
                      "h": line.get("homeMoneyline"), "a": line.get("awayMoneyline")} for line in game["lines"] or ()]
    lines = pd.DataFrame(rows)
    home, away = implied(lines["h"]), implied(lines["a"])
    margin = home + away
    lines["closing"] = (home / margin).where(margin.between(1, 1.15))  # anything else is an error in the data
    eastern = pd.to_datetime(lines["startDate"], utc=True).dt.tz_convert("America/New_York")
    lines["date"] = eastern.dt.strftime("%Y%m%d").astype(int)
    return lines.dropna().groupby(["date", "home", "away"], as_index=False)["closing"].mean()


STUDY = "https://data.mendeley.com/public-files/datasets/5mygfmbjsj/files/{}/file_downloaded"
STUDY_FILES = {"mlb": "190d8c3b-d958-450c-a18e-fafbe27f0f28", "nba": "2bb08727-1d71-4cd4-ae62-c52476141ac7",
               "nhl": "1376e998-3ab2-4967-bafd-cea5749f1434"}


def closing_file(league):
    path = Path(__file__).resolve().parents[1] / "data" / "raw" / league / "closing.csv"
    if not path.exists():
        request = urllib.request.Request(STUDY.format(STUDY_FILES[league]), headers={"User-Agent": "nocap-sports"})
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(request, timeout=60).read())
    return path


def study(league, games):
    """Closing chances from Edward Glush's study for Bet Better, by game. CC BY 4.0, doi.org/10.17632/5mygfmbjsj.1.

    Its dates are in universal time, so a night game can be listed a day late. The
    final score settles which game of a series each row is.
    """
    odds = pd.read_csv(closing_file(league), encoding="latin-1").replace({"Los Angeles Clippers": "LA Clippers"})
    odds["dated"] = pd.to_datetime(odds["date_utc"])
    odds = odds.rename(columns={"home_no_vig_close_prob": "closing"})
    key = ["home_team", "away_team", "home_score", "away_score"]
    odds, games = (t.assign(**{side: t[side].map(slug) for side in key[:2]}) for t in (odds, games))  # accents and periods differ
    games = games.assign(played=pd.to_datetime(games["date"].astype(str)))
    pairs = games.reset_index().merge(odds[[*key, "dated", "closing"]], on=key)
    pairs["late"] = (pairs["dated"] - pairs["played"]).dt.days
    pairs = pairs[pairs["late"].isin([0, 1])].sort_values("late")
    pairs = pairs.drop_duplicates([*key, "dated", "closing"])  # one game for each row, the nearest date first
    return pairs.groupby("index")["closing"].mean().reindex(games.index)  # some games are listed twice


def by_ratings(league):
    """Our primary model and the baseline on past games, for a league that uses nocap/engine, with closing odds."""
    data, about = parts(league)
    settings, seasons = about.SETTINGS[primary(league)], getattr(about, "ODDS_SEASONS", about.UNSEEN_SEASONS)
    history = games, _, _ = data.load(range(data.FIRST_SEASON, max(seasons) + 1))
    rated, _ = backtest.rate(*history, settings)
    everything = range(min(seasons) - 5, max(seasons) + 1)  # five earlier seasons fit the first blend
    results, weights = backtest.walk_forward(games, rated, everything, settings.noise, about.FIT_SEASONS)
    table = results.assign(ours=results["p"], baseline=backtest.baseline(games, about.FIT_SEASONS))
    slopes = results["season"].map({s: model.slope(w, settings.noise) for s, w in weights.items()})
    table["slope"] = slopes
    table["variance"] += getattr(about, "BOWL_DOUBT", 0) * table["postseason"]
    fitted = [results["season"].map({s: w[i] for s, w in weights.items()}) for i in (0, 1)]
    table["low"], table["high"] = model.range_around(league, results["p"], fitted, results["at_home"], results["gap"], table["variance"], settings.noise)
    if league in STUDY_FILES:
        names = {t: x["name"] for s in everything for t, x in schedule.teams(data.read_schedule(s)).items()}
        table["closing"] = study(league, table.assign(
            home_team=table["home"].map(names), away_team=table["away"].map(names),
            home_score=table["home_points"], away_score=table["away_points"]))
    else:
        odds = {"cbb": cbb, "cfb": cfb, "nfl": nfl}[league](data, everything)
        table = table.reset_index().merge(odds, on=["date", "home", "away"], how="left")
    return table, seasons


ODDS_EVENTS = 8  # how many of the latest Grand Slams we compare on, for each tour. One costs about 15 credits


def tennis(tour):
    """Our model on the latest Grand Slam main draws, with closing odds averaged over every bookmaker listed."""
    from nocap import acesapi
    from nocap.tennis import backtest, data, models
    from nocap.tennis.predictor import chance

    settings = models.SETTINGS[tour]
    matches = data.load(tour, range(data.FIRST_SEASON, max(models.TEST_SEASONS) + 1))
    rated, _ = backtest.rate(matches, settings)
    x = backtest.features(rated["gap"], rated["variance"], matches["five"], settings.noise)
    p, weights = backtest.walk_forward(matches, x, models.UNSEEN_SEASONS, models.FIT_SEASONS)
    table = matches.join(rated).assign(ours=p, baseline=0.5)
    slams = table[table["main"] & table["event"].isin(data.SLAMS) & table["season"].isin(models.UNSEEN_SEASONS)]
    events = slams.groupby("event_id")["day"].max().nlargest(ODDS_EVENTS).index
    rows = []
    for event in events:
        path = data.RAW / f"odds-{tour}-{event}.json"
        if not path.exists():
            path.write_text(json.dumps(acesapi.odds(tour, event)))
        rows += [{"id": int(match["match_id"]), "a": book["p1_close"], "b": book["p2_close"]}
                 for match in json.loads(path.read_text()) for book in match["books"] or ()]
    lines = pd.DataFrame(rows)
    a, b = implied(lines["a"]), implied(lines["b"])
    lines["closing"] = (a / (a + b)).where((a + b).between(1, 1.15))  # anything else is an error in the data
    table = slams[slams["event_id"].isin(events)].copy()
    table["closing"] = table["id"].map(lines.dropna().groupby("id")["closing"].mean())
    table["date"] = table["date"].str.replace("-", "").astype(int)
    weight = {name: table["season"].map(lambda s, i=i: weights[s][i]) for i, name in enumerate(("gap", "five"))}
    _, (table["low"], table["high"]) = chance(table["gap"], table["variance"], table["five"], settings, weight)
    return table, sorted(table["season"].unique())


def mlb():
    from nocap.mlb import backtest, data
    from nocap.mlb.predictor import TEAMS

    games = data.load_games()
    current, _ = backtest.build_features(games)
    table = backtest.walk_forward(games, current, [2026])
    table = table.assign(ours=table[primary("mlb")], baseline=table["mlb-home-rate"])
    table["closing"] = study("mlb", table.assign(
        home_team=table["home"].map(TEAMS), away_team=table["away"].map(TEAMS),
        home_score=games["home_runs"], away_score=games["away_runs"]))
    return table, [2026]


def odds_scale(p):
    return np.log(p / (1 - p)).to_numpy()


def main(league):
    table, seasons = mlb() if league == "mlb" else tennis(league) if league in TENNIS else by_ratings(league)
    listed = table[table["closing"].between(0.001, 0.999)].copy()
    names = ["baseline", "ours", "average", "closing"]
    listed["average"] = listed[["closing", "ours"]].mean(axis=1)
    if listed["season"].min() < min(seasons):
        # Weights from earlier seasons only. "rescaled" corrects the odds alone, so a
        # gain of "blend" over it is what our model adds.
        names += ["rescaled", "blend"]
        inputs = {"rescaled": ["closing"], "blend": ["closing", "ours"]}
        for name, columns in inputs.items():
            x, listed[name] = np.column_stack([odds_scale(listed[c]) for c in columns]), np.nan
            for season in seasons:
                past, now = (listed["season"] < season).to_numpy(), (listed["season"] == season).to_numpy()
                listed.loc[now, name] = expit(x[now] @ fit_logistic(x[past], listed.loc[past, "home_win"]))

    listed, every = (t[t["season"].isin(seasons)] for t in (listed, table))
    y = listed["home_win"]
    loss = {name: log_loss(listed[name], y).mean() for name in names}
    print(f"{primary(league)}, {min(seasons)}-{max(seasons)}: {len(listed):,} games with odds, {len(listed) / len(every):.0%} of the total")
    for name in names:
        found = compare(listed, name, "closing")
        print(f"{name:9} {json.dumps(score(listed[name], y))} against closing {found['log_loss_gain']:+.4f} {found['interval_95']}")
    if "blend" in names:
        found = compare(listed, "blend", "rescaled")
        print(f"blend against rescaled {found['log_loss_gain']:+.4f} {found['interval_95']}")
    if "low" in listed:
        print(f"Closing odds inside our 80% range: {listed['closing'].between(listed['low'], listed['high']).mean():.1%}")
    if league in TENNIS:  # do the odds differ more from ours where we say that we know less?
        for name, part in listed.groupby(pd.qcut(listed["variance"], 3, labels=["best known", "middle", "least known"]), observed=True):
            print(f"  {name:12} {len(part):4} matches  inside {part['closing'].between(part['low'], part['high']).mean():.1%}, "
                  f"typical distance from the odds {(part['closing'] - part['ours']).abs().median():.3f}, typical range {(part['high'] - part['low']).median():.3f}")
    print(f"Share of the way from the baseline to closing odds: {(loss['baseline'] - loss['ours']) / (loss['baseline'] - loss['closing']):.0%}")
    for season, part in listed.groupby("season"):
        print(season, len(part), *(f"{name} {log_loss(part[name], part['home_win']).mean():.4f}" for name in ("ours", "closing")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("league", choices=["atp", "cbb", "cfb", "mlb", "nba", "nfl", "nhl", "wta"])
    main(parser.parse_args().league)
