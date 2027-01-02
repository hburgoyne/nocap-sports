import collections, json, urllib.error
from nocap import acesapi as A
# Shapes and totals only: this log is public.
def shape(x, d=0):
    if isinstance(x, dict): return {k: shape(v, d+1) for k, v in x.items()} if d < 4 else "dict"
    if isinstance(x, list): return [shape(x[0], d+1), len(x)] if x else []
    return type(x).__name__
def ask(site, tool, body):
    try:
        out, left = A._ask_one(site, tool, body); print("\n##", site, tool, body, "left", left); return out
    except urllib.error.HTTPError as e: print("\n##", site, tool, body, "HTTP", e.code, e.read(300))
    except Exception as e: print("\n##", site, tool, type(e).__name__, e)
def tally(ms):
    for f in ("status","outcome","surface","indoor","draw","round","season"): print(f, dict(collections.Counter(str(m.get(f)) for m in ms).most_common(14)))
    print("nulls", {k: sum(m.get(k) is None for m in ms) for k in ms[0]})
    print("clock", collections.Counter((m.get("starts_at") or "none")[11:16] for m in ms).most_common(12), "distinct", len({(m.get("starts_at") or "")[11:] for m in ms}))
    print("dates", min(m["match_date"] or "" for m in ms), max(m["match_date"] or "" for m in ms), "mismatch", sum((m.get("starts_at") or "")[:10] != m["match_date"] for m in ms))
H, C = A.SITES
for s in (H, C):
    x = ask(s, "get_data_status", {})
    if x: print(json.dumps({k: v for k, v in x.items() if k not in ("league_latest",)})[:3500])
for lg in ("tennis", "wta"):
    x = ask(H, "get_schedule", {"days": 14, "league": lg})
    if x: print(shape({k: v for k, v in x.items() if k != "matches"})); print(shape(x["matches"][:1])); x["matches"] and tally(x["matches"]); print(x.get("note"))
for y in (2026, 2012):
    x = ask(H, "get_matches", {"season": y, "limit": 500})
    if x: print(x["count"], x["next_offset"], x.get("note")); tally(x["matches"])
