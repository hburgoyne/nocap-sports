"""Choose the games for the homepage chart.

    python scripts/homepage_chart.py ratings/cbb-roster-ratings.json homepage.json   # what the morning job does
    python scripts/homepage_chart.py --embed homepage.json        # refresh the page's backup copy

The page loads the first from the `ratings` branch. It shows the backup copy
only if that fails.
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from nocap.cbb import chart, data

PAGE = Path(__file__).resolve().parents[1] / "public" / "index.html"


def main(first, second):
    if first == "--embed":
        backup = json.dumps(json.loads(Path(second).read_text()), separators=(",", ":"))
        pattern = r'(<script type="application/json" id="backup">).*?(</script>)'
        page, count = re.subn(pattern, lambda m: m[1] + backup + m[2], PAGE.read_text(), flags=re.S)
        assert count == 1
        PAGE.write_text(page)
        return
    ratings = json.loads(Path(first).read_text())
    chosen = chart.choose(data.read_schedule(ratings["season"]), ratings, datetime.now(timezone.utc))
    Path(second).write_text(json.dumps(chosen, separators=(",", ":")))
    real = [line for line in chosen["lines"] if "date" in line]
    print(f"{len(chosen['lines'])} lines: {sum(line['recorded'] for line in real)} in the live record, "
          f"{len(real)} real, through {max((line['date'] for line in real), default='-')}.")


if __name__ == "__main__":
    main(*sys.argv[1:])
