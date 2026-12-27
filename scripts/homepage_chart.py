"""Redraw the homepage chart from today's published ratings.

Each line is one team's chance of winning at North Carolina on the day Duke
visits. The teams are spread evenly from the best to those with almost no
chance. The page works without JavaScript; site.js lets
people pick a line.

    python scripts/homepage_chart.py
"""

import re
from datetime import date
from html import escape
from pathlib import Path

from nocap.cbb.predictor import current_ratings, estimate

PAGE = Path(__file__).resolve().parents[1] / "public" / "index.html"
HOME, PICKED, GAME_DAY = "north-carolina", "duke", date(2027, 3, 6)
LINES, STEP, LONGEST_ODDS = 56, 6, 0.03


def main():
    ratings = current_ratings()
    lines = []
    for team in ratings["teams"]:
        if team["id"] != HOME:
            p, (low, high) = estimate(HOME, team["id"], GAME_DAY, False, ratings)
            if 1 - p > LONGEST_ODDS:
                lines.append((1 - p, 1 - high, 1 - low, team))
    top, bottom = (f(line[3]["rating"] for line in lines) for f in (max, min))
    chosen = {PICKED: next(line for line in lines if line[3]["id"] == PICKED)}
    for i in range(LINES):
        target = top - (top - bottom) * i / (LINES - 1)
        line = min(lines, key=lambda line: abs(line[3]["rating"] - target))
        chosen[line[3]["id"]] = line
    lines = sorted(chosen.values(), key=lambda line: -line[0])

    rows = []
    for i, (p, low, high, team) in enumerate(lines):
        x, left, right = 100 * p, 100 * low, 100 * high
        on = ' class="on"' if team["id"] == PICKED else ""
        rows.append(
            f'<g{on} data-team="{escape(team["name"])}" data-p="{x:.0f}" data-low="{left:.0f}" data-high="{right:.0f}" '
            f'transform="translate(0 {i * STEP})"><rect class="hit" width="100" height="{STEP}"/>'
            f'<rect class="band" x="{left:.1f}" y="1" width="{right - left:.1f}" height="{STEP - 2}"/>'
            f'<rect class="tick" x="{x - 0.4:.1f}" width=".8" height="{STEP}"/></g>'
        )
    chart = (
        f'<svg class="field" viewBox="0 0 100 {len(lines) * STEP}" preserveAspectRatio="none" aria-hidden="true">\n'
        + "\n".join(rows) + "\n</svg>"
    )
    page = PAGE.read_text()
    page, count = re.subn(r"(<!-- chart -->\n).*?(\n<!-- /chart -->)", lambda m: m[1] + chart + m[2], page, flags=re.S)
    assert count == 1
    PAGE.write_text(page)
    print("The page's text should say:", [round(100 * x) for x in chosen[PICKED][:3]])


if __name__ == "__main__":
    main()
