"""The homepage chart: smooth, real where possible, and soonest first."""

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from nocap.cbb import chart

NOW = datetime(2026, 12, 27, 9, tzinfo=timezone.utc)
COUNT = 100
RATINGS = {
    "model": "cbb-roster-ratings", "season": 2027, "results_through": "2026-12-26",
    "teams": [{"id": f"team-{i}", "name": f"Team {i}", "rating": 30 - i / 2} for i in range(COUNT)],
    "covariance": [[8.0 if i == j else 0.0 for j in range(i + 1)] for i in range(COUNT)],
}


def schedule(games, seed=0):
    rng = np.random.default_rng(seed)
    pairs = [rng.choice(COUNT, 2, replace=False) for _ in range(games)]
    return pd.DataFrame([
        {"id": n, "startDate": (NOW + timedelta(hours=2 + n)).isoformat(), "status": "scheduled",
         "homeTeam": f"Team {h}", "awayTeam": f"Team {a}", "neutralSite": n % 7 == 0}
        for n, (h, a) in enumerate(pairs)
    ])


def test_a_full_schedule_gives_a_smooth_curve_of_real_games():
    chosen = chart.choose(schedule(1500), RATINGS, NOW)
    p = [line["p"] for line in chosen["lines"]]
    assert len(p) == chart.LINES and p == sorted(p, reverse=True)
    assert p[0] > 97 and p[-1] < 3 and max(-np.diff(p)) < 6
    assert all("date" in line for line in chosen["lines"])
    assert len({line["claim"] for line in chosen["lines"]}) == chart.LINES
    recorded = [line for line in chosen["lines"] if line["recorded"]]
    assert recorded and all(line["date"] <= "2026-12-29" for line in recorded)
    featured = chosen["lines"][chosen["featured"]]
    assert featured["date"] <= "2027-01-03"


def test_made_up_matchups_only_fill_gaps_and_have_no_date():
    games = schedule(12)
    chosen = chart.choose(games, RATINGS, NOW)
    real = [line for line in chosen["lines"] if "date" in line]
    assert len(chosen["lines"]) == chart.LINES and 0 < len(real) <= 12
    assert "date" in chosen["lines"][chosen["featured"]]


def test_no_games_left():
    past = schedule(3).assign(status="final")
    chosen = chart.choose(past, RATINGS, NOW)
    assert len(chosen["lines"]) == chart.LINES and not any("date" in line for line in chosen["lines"])
