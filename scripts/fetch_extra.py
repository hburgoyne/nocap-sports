import json
from nocap.cbb import data
for s in range(2005, 2028):
    for name, path in (("recruits", "recruiting/players"),):
        f = data.RAW / f"{s}-{name}.json"
        if not f.exists():
            rows = data._get(path, year=s - 1)
            f.write_text(json.dumps(rows)); print("::notice::", s, name, len(rows), sum(r.get("athleteId") is not None for r in rows), sum(r.get("rating") is not None for r in rows))
