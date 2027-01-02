import collections, json, subprocess, sys
import pandas as pd
from nocap.tennis import data
ok = True
for t in data.TOURS:
    try: data.download(t, range(2026, 2006, -1))
    except Exception as e: print("STOPPED", t, type(e).__name__, e); ok = False
subprocess.run([sys.executable, "scripts/archive.py", "save", "tennis"], check=True)
for t in data.TOURS:
    f = pd.concat([pd.DataFrame(json.loads(p.read_text())).drop(columns="sets") for p in sorted(data.RAW.glob(f"{t}-*.json"))], ignore_index=True)
    print("\n##", t, len(f), "dup ids", f.match_id.duplicated().sum())
    print(pd.crosstab(f.season, [f.draw]).to_string())
    for c in ("status", "outcome", "surface", "draw", "round"): print(f[c].value_counts(dropna=False).to_dict())
    print("null start", f.starts_at.isna().sum(), "null surface by season", f.surface.isna().groupby(f.season).sum().to_dict())
    print("numeric ids", f.match_id.astype(str).str.fullmatch(r"\d+").all(), f.player1_id.astype(str).str.fullmatch(r"\d+").all())
    done = f[(f.status == "final")]
    long = pd.concat([done[["season","match_date","tournament_id","round_order","draw",f"player{i}_id",f"player{i}"]].set_axis(["season","date","t","o","draw","p","n"], axis=1) for i in (1, 2)])
    print("same player twice on a date, share by season", long.duplicated(["p","date"]).groupby(long.season).mean().round(3).to_dict())
    g = long.sort_values(["t","p","o"]); nxt = g.groupby(["t","p","draw"]).date.shift(-1)
    print("later round on an earlier date", (nxt < g.date).groupby(g.season).sum().to_dict())
    print("later round on the same date", (nxt == g.date).groupby(g.season).sum().to_dict())
    span = f.groupby(["season","tournament_id"]).match_date.nunique(); print("distinct dates per event", span.groupby("season").median().to_dict())
    names = long.drop_duplicates("p"); print("players", len(names), "names shared", names.n.duplicated().sum(), "ids with several names", (long.groupby("p").n.nunique() > 1).sum())
    w = f[["sets1","sets2"]].max(axis=1); five = f[w == 3]; print("best of five by event", five.tournament.value_counts().head(14).to_dict())
    print("sets inconsistent", ((f.outcome=="completed") & (f.sets1 == f.sets2)).sum(), "winner mismatch", ((f.outcome=="completed") & ((f.sets1 > f.sets2) != (f.winner_id == f.player1_id))).sum())
    print("player1 wins", (f.winner_id == f.player1_id)[f.outcome == "completed"].groupby(f.season).mean().round(3).to_dict())
    print("events", f.tournament.nunique(), f[f.season == 2025].tournament.value_counts().head(70).to_dict())
