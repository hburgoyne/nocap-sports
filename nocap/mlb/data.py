"""Download and read Retrosheet game logs.

The information used here was obtained free of charge from and is copyrighted
by Retrosheet. Interested parties may contact Retrosheet at
"www.retrosheet.org".

Files come from the Chadwick Bureau's public copy, pinned to one commit and
checked against saved SHA-256 hashes, so everyone tests on identical data.
"""

import hashlib
import json
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "retrosheet"
MANIFEST = ROOT / "data" / "retrosheet-manifest.json"

COMMIT = "96130713c01dcd970e8aa9acf8d9e204ca199c8c"
BASE_URL = f"https://raw.githubusercontent.com/chadwickbureau/retrosheet/{COMMIT}/seasons"
SEASONS = range(1995, 2027)

# Teams that moved or were renamed keep one id, the most recent.
FRANCHISE = {"CAL": "ANA", "FLO": "MIA", "MON": "WAS", "OAK": "ATH"}

# Position of each field in a game log row, counting from zero.
_FIELDS = {
    "date": 0, "game_number": 1, "away": 3, "home": 6,
    "away_runs": 9, "home_runs": 10, "completion": 13, "park": 16,
    "away_starter": 101, "away_starter_name": 102,
    "home_starter": 103, "home_starter_name": 104,
}
_BATTING = {"ab": 0, "h": 1, "d": 2, "t": 3, "hr": 4, "hbp": 8, "bb": 9, "k": 11}
_FIELDS |= {f"away_{k}": 21 + v for k, v in _BATTING.items()}
_FIELDS |= {f"home_{k}": 49 + v for k, v in _BATTING.items()}
# Putouts: the number of outs each team recorded while pitching.
_FIELDS |= {"away_outs": 43, "home_outs": 71}

_TEXT = {
    "date", "game_number", "away", "home", "completion", "park",
    "away_starter", "away_starter_name", "home_starter", "home_starter_name",
}


def _file_name(season):
    return f"gl{season}.txt" if season == 2024 else f"GL{season}.TXT"


def download(seasons=SEASONS):
    """Fetch any missing seasons and check every file against the manifest."""
    RAW.mkdir(parents=True, exist_ok=True)
    expected = json.loads(MANIFEST.read_text())["sha256"]
    for season in seasons:
        path = RAW / f"{season}.txt"
        if not path.exists():
            url = f"{BASE_URL}/{season}/{_file_name(season)}"
            with urllib.request.urlopen(url, timeout=60) as response:
                path.write_bytes(response.read())
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected[str(season)]:
            raise ValueError(f"{path} does not match the manifest. Delete it and try again.")


def read_game_log(path):
    """Read one raw file into a table with one row per completed game."""
    raw = pd.read_csv(path, header=None, dtype=str, keep_default_na=False, encoding="latin-1")
    games = pd.DataFrame({name: raw[i] for name, i in _FIELDS.items()})
    for column in games.columns.difference(list(_TEXT)):
        games[column] = pd.to_numeric(games[column], errors="coerce")

    games["date"] = games["date"].astype(int)
    # A suspended game finishes on a later date. Its result is not known until then.
    finished = pd.to_numeric(games["completion"].str.split(",").str[0], errors="coerce")
    games["known_on"] = finished.fillna(games["date"]).astype(int)
    games["season"] = games["date"] // 10000
    for side in ("home", "away"):
        games[side] = games[side].replace(FRANCHISE)
    # Ties have no winner. They are rare and end only games stopped by weather.
    games = games[games["home_runs"] != games["away_runs"]].copy()
    games["home_win"] = (games["home_runs"] > games["away_runs"]).astype(int)
    return games.drop(columns="completion")


def load_games(seasons=SEASONS):
    """Every completed regular-season game, in date order."""
    download(seasons)
    games = pd.concat([read_game_log(RAW / f"{s}.txt") for s in seasons])
    return games.sort_values(["date", "home", "game_number"], kind="stable").reset_index(drop=True)
