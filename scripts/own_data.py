"""Run our models on your own data. docs/your-own-data.md describes the file.

    python scripts/own_data.py nba games.csv                     # check the file, and test the model on it
    python scripts/own_data.py nba games.csv --ratings mine.json # also write ratings, to predict from
"""

import argparse
import importlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from nocap.catalog import current_season, primary, slug
from nocap.engine import backtest, schedule
from nocap.nhl.data import learned
from nocap.scoring import score

LEAGUES = ["cbb", "cfb", "nba", "nhl"]
COLLEGE = {"cbb", "cfb"}
NEEDED = ["starts_at", "home", "away", "home_points", "away_points"]
YES_OR_NO = {"true": True, "1": True, "yes": True, "false": False, "0": False, "no": False, "": False}


def read(path, league):
    """The file as the table that every league's data.py makes, or an error that says which rows to fix."""
    table = pd.read_csv(path, dtype=str, keep_default_na=False).rename(columns=str.strip)
    table = table.apply(lambda column: column.str.strip())
    needed = NEEDED + ["home_conference", "away_conference"] * (league in COLLEGE)
    if missing := [column for column in needed if column not in table]:
        raise ValueError(f"Missing columns: {', '.join(missing)}.")

    def check(good, problem):
        if not good.all():
            rows = ", ".join(str(i + 2) for i in good.index[~good][:5])
            raise ValueError(f"{problem} Lines: {rows}{' and more' if (~good).sum() > 5 else ''}.")

    check(table["starts_at"].str.contains(r"T.*(?:Z|[+-]\d\d:?\d\d)$"), "starts_at needs a date, a time, and a zone, such as 2027-01-16T18:00:00-05:00.")
    starts = pd.to_datetime(table["starts_at"], utc=True, errors="coerce", format="ISO8601")
    check(starts.notna(), "starts_at is not a real time.")
    for column in needed[1:3] + needed[5:]:
        check(table[column] != "", f"{column} is empty.")
    home, away = table["home"].map(slug), table["away"].map(slug)
    check(home != away, "A team cannot play itself.")
    scores = table[["home_points", "away_points"]]
    blank = (scores == "").all(axis=1)
    real = scores.apply(lambda column: column.str.fullmatch(r"\d+(?:\.0+)?")).all(axis=1)
    check(blank | real, "Give both scores as whole numbers, or leave both empty for a game not played yet.")
    check(blank | (starts <= pd.Timestamp.now(tz="UTC")), "A game in the future cannot have a score.")
    flags = {}
    for column in ("neutral_site", "postseason"):
        flags[column] = table.get(column, pd.Series("", table.index)).str.lower().map(YES_OR_NO)
        check(flags[column].notna(), f"{column} must be true or false.")
    day = starts.dt.tz_convert("America/New_York").dt.date
    check(~pd.DataFrame({"day": day, "home": home, "away": away}).duplicated(), "This game is listed twice.")

    games = pd.DataFrame({
        "id": table.index, "startDate": starts.dt.strftime("%Y-%m-%dT%H:%M:%SZ"), "startTimeTbd": False,
        "status": blank.map({True: "scheduled", False: "final"}),
        "neutralSite": flags["neutral_site"].astype(bool),
        "seasonType": flags["postseason"].map({True: "postseason", False: "regular"}),
        "season": [current_season(league, date) for date in day],
    })
    for side, ids in (("home", home), ("away", away)):
        games[f"{side}Team"], games[f"{side}TeamId"] = table[side], ids
        games[f"{side}Conference"] = table[f"{side}_conference"] if league in COLLEGE else league.upper()
        games[f"{side}Points"] = pd.to_numeric(scores[f"{side}_points"])
        if league == "nhl":
            games[f"{side}Shots"] = pd.to_numeric(table.get(f"{side}_shots", pd.Series("", table.index)), errors="coerce")
    return games


def history(listed, league):
    """Finished games, each season's conferences, and no roster facts, as `load` in each data.py gives them."""
    seasons = {int(s): part for s, part in listed.groupby("season")}
    extra = ["homeShots", "awayShots"] if league == "nhl" else []
    games = pd.concat([schedule.finished(part, s).join(part[extra]) for s, part in seasons.items()]).reset_index(drop=True)
    if games.empty:
        raise ValueError("No game in this file has a score yet.")
    if league == "nhl":
        games["learn"] = learned(games)
    return games, {s: {t: about["conference"] for t, about in schedule.teams(part).items()} for s, part in seasons.items()}, {}


def report(listed, games):
    """What we read, so that a wrong file is easy to spot."""
    for season, part in games.groupby("season"):
        sides = pd.concat([part["home"], part["away"]]).value_counts()
        print(f"{season}: {len(part):,} results, {len(sides)} teams, {sides.min()} to {sides.max()} games each, "
              f"home teams won {part['home_win'].mean():.1%}")
        if len(few := sides[sides < sides.median() / 4]):
            print(f"  Few games, so check for a second spelling or a team from outside the league: {', '.join(few.index[:8])}")
    print(f"{(listed['status'] == 'scheduled').sum():,} games not played yet")


def test(league, past, settings, about):
    """Log loss on each season that has at least one before it, set before each day's games."""
    games = past[0]
    seasons = sorted(games["season"].unique())[1:]
    if not seasons:
        return print("The test needs at least two seasons.")
    rated, _ = backtest.rate(*past, settings)
    results, _ = backtest.walk_forward(games, rated, seasons, settings.noise, about.FIT_SEASONS)
    simple = backtest.baseline(games, about.FIT_SEASONS)[results.index]
    for name, p in ((primary(league), results["p"]), (about.BASELINE, simple)):
        print(f"{name}: log loss {score(p, results['home_win'])['log_loss']:.4f} on {len(results):,} games")


def ratings(league, listed, past, settings, now):
    """A ratings file in the format that our predictors read."""
    games, conferences, rosters = past
    _, rated = backtest.rate(*past, settings)
    season, opening = current_season(league, now), None
    if season in conferences and rated.season != season:  # no results yet, so last season's ratings are carried into this one
        rated.start_season(season, conferences[season], rosters)
        opening = str(pd.to_datetime(listed.loc[listed["season"] == season, "startDate"]).min().date())
    names = {t: about for part in conferences for t, about in schedule.teams(listed[listed["season"] == part]).items()}
    last = str(games["date"].max())
    return {
        "model": primary(league),
        "season": int(rated.season),
        "updated_at": now.isoformat(timespec="seconds"),
        "results_through": f"{last[:4]}-{last[4:6]}-{last[6:]}",
        **({"uncertain_from": opening} if opening else {}),
        "missing_results": schedule.missing_results(listed, now),
        "upcoming": schedule.upcoming(listed, now),
        "teams": [{"id": t, **names[t], "rating": round(float(rated.rating[i]), 3), "home_edge": round(float(rated.home_edge(t)), 3),
                   "last_played": None if (day := rated.last_played.get(t)) is None else str((pd.Timestamp("2000-01-01") + pd.Timedelta(days=int(day))).date())}
                  for t, i in rated.index.items()],
        "covariance": [[round(float(v), 4) for v in row[: i + 1]] for i, row in enumerate(rated.spread)],
    }


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("league", choices=LEAGUES)
    parser.add_argument("games", type=Path)
    parser.add_argument("--ratings", type=Path, help="write ratings here")
    args = parser.parse_args(args)
    about = importlib.import_module(f"nocap.{args.league}.models")
    settings = about.SETTINGS[primary(args.league)]
    try:
        listed = read(args.games, args.league)
        past = history(listed, args.league)
    except ValueError as error:
        sys.exit(str(error))
    report(listed, past[0])
    test(args.league, past, settings, about)
    if args.ratings:
        args.ratings.write_text(json.dumps(ratings(args.league, listed, past, settings, datetime.now(timezone.utc))))
        print(f"Wrote {args.ratings}")


if __name__ == "__main__":
    main()
