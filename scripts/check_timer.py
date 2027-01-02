"""Fail if the AWS timer has stopped starting the hourly server check, so that GitHub tells us.

    GITHUB_TOKEN=... python scripts/check_timer.py

If the timer's token expires, no job starts, so no job can fail. GitHub's own schedule
runs this, with GitHub's own token, so it does not depend on AWS. It needs nothing installed.
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

RUNS = "https://api.github.com/repos/hburgoyne/nocap-sports/actions/workflows/pregame.yml/runs?branch=main&event=workflow_dispatch&per_page=100"
LATE = timedelta(minutes=130)  # two hourly checks missed, and time for one to finish


def runs():
    request = urllib.request.Request(RUNS, headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["workflow_runs"]


def problem(found, now):
    """What is wrong, or None. Only server checks count, by the title that pregame.yml gives them. One started by hand looks the same as one from AWS."""
    passed = [run["created_at"] for run in found if run["display_title"] == "Server check" and run["conclusion"] == "success"]
    if passed and now - datetime.fromisoformat(max(passed)) < LATE:
        return None
    return (f"The last server check that passed began at {max(passed, default='no time we can see')}. Either the server is down, "
            "or the timer has stopped, which stops the NBA pregame updates too. See \"If the timers stop\" in docs/pregame.md.")


if __name__ == "__main__":
    if found := problem(runs(), datetime.now(timezone.utc)):
        sys.exit(found)
    print("A server check passed lately. AWS probably started it, but one started by hand looks the same.")
