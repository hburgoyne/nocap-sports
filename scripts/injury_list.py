"""Bring back the NBA injury list that the live server uses, or replace it.

    python scripts/injury_list.py fetch    # into data/raw/nba/injuries-current.json
    python scripts/injury_list.py save     # from there, unless a newer one is already saved

Needs SUPABASE_SECRET_KEY. The list is an input that we do not publish, so it never goes on a
public branch. league.py and pregame.py work on the file, and only these two steps hold the key.
"""

import json
import sys

import archive

from nocap.nba import injuries

REST = archive.URL.replace("storage/v1/object", "rest/v1")


def fetch():
    """The saved list, or {} if there is none yet. Also left in the file, where an older one must not stay if this fails."""
    path = injuries.current_file()
    path.unlink(missing_ok=True)
    rows = json.loads(archive.ask(f"{REST}/live_inputs?name=eq.{injuries.NAME}&select=content", None, method="GET"))
    found = rows[0]["content"] if rows else {}
    injuries.write_current(found)
    return found


def save():
    found = injuries.read_current()
    if not found:
        return print("No injury list to save.")
    archive.ask(f"{REST}/rpc/save_live_input", json.dumps({"name": injuries.NAME, "checked_at": found["checked_at"], "content": found}).encode())
    print("Saved the injury list.")


if __name__ == "__main__":
    if sys.argv[1:] not in (["fetch"], ["save"]):
        sys.exit(__doc__)
    {"fetch": fetch, "save": save}[sys.argv[1]]()
