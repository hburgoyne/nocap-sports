"""Recent final scores from The Odds API, a backup for when our main source falls behind.

Its terms allow commercial use, storage, and training, but not passing the data on.
Get a free key at https://the-odds-api.com and set it as ODDS_API_KEY. The free plan
has 500 credits a month, and one call costs two. Only scores are read, never odds.
"""

import json
import os
import urllib.request

from nocap.catalog import slug

URL = "https://api.the-odds-api.com/v4/sports/{}/scores/?daysFrom=3&apiKey={}"
SPORTS = {"nhl": "icehockey_nhl"}


def final_scores(league):
    """Games finished in the last three days, by the source's id, as nocap/engine/backup.py wants them."""
    with urllib.request.urlopen(URL.format(SPORTS[league], os.environ["ODDS_API_KEY"]), timeout=60) as response:
        print(f"The Odds API: {response.headers.get('x-requests-remaining')} credits left this month.")
        games = json.load(response)
    found = {}
    for game in games:
        points = {slug(side["name"]): side["score"] for side in game["scores"] or ()}
        home, away = slug(game["home_team"]), slug(game["away_team"])
        if game["completed"] and points.get(home) and points.get(away):
            found[game["id"]] = {"start": game["commence_time"], "home": home, "away": away,
                                 "home_points": int(points[home]), "away_points": int(points[away])}
    return found
