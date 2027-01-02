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
