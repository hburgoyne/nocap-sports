"""Fail if the live server does not answer, so that GitHub tells us.

    python scripts/check_server.py

It needs nothing installed. It lists the tools without using one, so it does not count as use.
"""

import json
import sys
import time
import urllib.request

SERVER = "https://nocap.tools/mcp"


def problem(url=SERVER):
    """What is wrong with the server, or None."""
    request = urllib.request.Request(
        url, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "nocap-health"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return None if json.load(response)["result"]["tools"] else "no tools"
    except (OSError, ValueError, KeyError) as error:
        return f"{type(error).__name__} {getattr(error, 'code', '')}".strip()


def main(wait=30):
    if problem():
        time.sleep(wait)  # one bad moment is not an outage
        if found := problem():
            sys.exit(f"The live server does not work: {found}. Look at its logs on Vercel.")
    print("The server answers.")


if __name__ == "__main__":
    main()
