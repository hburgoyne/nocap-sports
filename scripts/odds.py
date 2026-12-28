"""Compare our models with closing betting odds, as an outside yardstick. No model uses odds.

    python scripts/odds.py nfl

Prints totals only. The odds come from each league's own data source, with the
bookmaker's margin removed by scaling each pair of prices to add up to 100%.
"""

import argparse
import json

import numpy as np
import pandas as pd
from league import parts

from nocap.catalog import primary
from nocap.engine import backtest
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


def cbb(data, seasons):
    """The average over every bookmaker listed for a game."""
    rows = []
    for season in seasons:
        path = data.RAW / f"{season}-lines.json"
        if not path.exists():
            path.write_text(json.dumps(data.fetch_season(season, "lines", "gameId")))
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


CLOSING = {"cbb": cbb, "nfl": nfl}


def main(league):
    data, about = parts(league)
    model, seasons = primary(league), about.UNSEEN_SEASONS
    settings = about.SETTINGS[model]
    history = games, _, _ = data.load(range(data.FIRST_SEASON, max(seasons) + 1))
    rated, _ = backtest.rate(*history, settings)
    everything = range(min(seasons) - 5, max(seasons) + 1)  # five earlier seasons fit the first blend
    results, _ = backtest.walk_forward(games, rated, everything, settings.noise, about.FIT_SEASONS)
    results = results.assign(ours=results["p"], baseline=backtest.baseline(games, about.FIT_SEASONS))
    table = results.reset_index().merge(CLOSING[league](data, everything), on=["date", "home", "away"], how="left")
    listed = table[table["closing"].notna()].copy()

    both = np.log(listed[["closing", "ours"]] / (1 - listed[["closing", "ours"]])).to_numpy()
    listed["average"] = listed[["closing", "ours"]].mean(axis=1)
    listed["blend"] = np.nan
    for season in seasons:  # weights from earlier seasons only
        past, now = (listed["season"] < season).to_numpy(), (listed["season"] == season).to_numpy()
        listed.loc[now, "blend"] = expit(both[now] @ fit_logistic(both[past], listed.loc[past, "home_win"]))

    listed, all_games = (t[t["season"].isin(seasons)] for t in (listed, table))
    scores = {name: score(listed[name], listed["home_win"]) for name in ("baseline", "ours", "average", "blend", "closing")}
    loss = {name: log_loss(listed[name], listed["home_win"]).mean() for name in scores}
    print(json.dumps({
        "model": model, "seasons": [min(seasons), max(seasons)], "games": len(listed),
        "share_of_games_with_odds": round(len(listed) / len(all_games), 3),
        "scores": scores,
        "share_of_the_way_to_the_odds": round((loss["baseline"] - loss["ours"]) / (loss["baseline"] - loss["closing"]), 3),
        "against_closing": [compare(listed, name, "closing") | {"model": name} for name in ("ours", "average", "blend")],
        "by_season": {str(s): [len(g), *(round(float(log_loss(g[n], g["home_win"]).mean()), 4) for n in ("ours", "closing"))]
                      for s, g in listed.groupby("season")},
    }, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("league", choices=list(CLOSING))
    main(parser.parse_args().league)
