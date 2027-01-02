"""Download and read tennis results.

Data from AcesAPI. See nocap/acesapi.py for its terms. Raw files stay out of this repo.
"""

import json
from pathlib import Path

from nocap import acesapi

RAW = Path(__file__).resolve().parents[2] / "data" / "raw" / "tennis"
TOURS = ("atp", "wta")
FIRST_SEASON = 2007
FIRST_QUALIFYING = 2022  # the source has no qualifying matches before this


def download(tour, seasons):
    """Fetch any seasons that are not already saved on this machine."""
    RAW.mkdir(parents=True, exist_ok=True)
    for season in seasons:
        path = RAW / f"{tour}-{season}.json"
        if not path.exists():
            found = acesapi.matches(tour, season, "all" if season >= FIRST_QUALIFYING else "main")
            if not found:
                raise ValueError(f"The source listed no {tour} matches for {season}.")
            path.write_text(json.dumps(found))


SLAMS = ("Australian Open", "Roland Garros", "French Open", "Wimbledon", "US Open")
SURFACE = {"carpet": "hard"}  # indoor carpet plays most like a hard court, and no tour event uses it now


def read(tour, season):
    """Every match of one season, played or not, one row each.

    Dates are in universal time. A few rounds are dated before the ones that led to
    them, so `date` is moved to the latest date either player had reached in that event.
    """
    import pandas as pd

    rows, reached = [], {}
    matches = json.loads((RAW / f"{tour}-{season}.json").read_text())
    for m in sorted(matches, key=lambda m: (m["round_order"] or 0, m["match_date"])):
        players, event = (str(m["player1_id"]), str(m["player2_id"])), m["tournament_id"]
        date = max(m["match_date"], *(reached.get((event, p), "") for p in players))
        reached |= {(event, p): date for p in players}
        rows.append({
            "id": int(m["match_id"]), "season": season, "date": date, "starts_at": m["starts_at"], "listed": m["match_date"],
            "event": m["tournament"], "event_id": event, "round": m["round"], "main": m["draw"] == "main", "status": m["status"], "outcome": m["outcome"],
            "surface": SURFACE.get(m["surface"], m["surface"]), "a": players[0], "b": players[1], "a_name": m["player1"], "b_name": m["player2"],
            "a_sets": m["sets1"], "b_sets": m["sets2"], "a_games": m["games1"], "b_games": m["games2"],
            "winner": None if m["winner_id"] is None else str(m["winner_id"]),
        })
    table = pd.DataFrame(rows)
    table["five"] = tour == "atp" and table["main"] & table["event"].isin(SLAMS)
    return table


def load(tour, seasons):
    """Completed matches in date order, with what the ratings learn from. Retirements, walkovers, and defaults are left out."""
    import pandas as pd

    table = pd.concat([read(tour, season) for season in seasons], ignore_index=True)
    table = table[(table["status"] == "final") & (table["outcome"] == "completed") & (table["a_games"] + table["b_games"] > 0)].copy()
    table["day"] = (pd.to_datetime(table["date"]) - pd.Timestamp("2000-01-01")).dt.days
    table["share"] = 100 * (table["a_games"] - table["b_games"]) / (table["a_games"] + table["b_games"])
    table["home_win"] = (table["a_sets"] > table["b_sets"]).astype(int)  # the name that the shared scoring code uses. Nobody is at home
    table["surface"] = table["surface"].where(table["surface"].notna(), None)
    return table.sort_values(["day", "id"], kind="stable").reset_index(drop=True)
