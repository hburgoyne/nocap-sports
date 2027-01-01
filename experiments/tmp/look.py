"""Temporary: what the college football data looks like. Totals only."""
import json, pandas as pd
from nocap.cfb import data
for s in range(data.FIRST_SEASON, 2027):
    g = pd.DataFrame(json.loads((data.RAW / f"{s}.json").read_text()))
    if s in (2001, 2026): print(sorted(g.columns)); print(g.dtypes.astype(str).to_dict())
    t = data.read_schedule(s); post = t["seasonType"] == "postseason"
    teams = set(t["homeTeamId"]) | set(t["awayTeamId"]); d = t["status"] == "final"
    print(s, "all", len(g), "fbs-fbs", len(t), "teams", len(teams), "final", d.sum(), "noscore", (d & t["homePoints"].isna()).sum(), "ties", (d & (t.homePoints == t.awayPoints)).sum(),
          "post", post.sum(), "post not neutral", (post & ~t.neutralSite).sum(), "reg neutral", (~post & t.neutralSite).sum(), "tbd", t.startTimeTbd.sum(), "dupe ids", t.id.duplicated().sum(),
          "classes", g["homeClassification"].value_counts(dropna=False).to_dict(), "noconf", t.homeConference.isna().sum() + t.awayConference.isna().sum(), "types", t.seasonType.value_counts().to_dict(),
          "midnight", pd.to_datetime(t.startDate, utc=True).dt.hour.isin([4,5]).sum())
t = data.read_schedule(2026)
print("2026 teams:", sorted(set(t.homeTeam) | set(t.awayTeam)))
print("conferences:", {s: sorted(set(data.read_schedule(s).homeConference.dropna())) for s in (2001, 2010, 2026)})
g = pd.DataFrame(json.loads((data.RAW / "2026.json").read_text()))
left = g[~g.completed.eq(True) & (g.startDate > "2026-12-25")]
print("left, as listed:", left[["id","startDate","startTimeTBD","homeTeam","awayTeam","homeId","awayId","homeClassification","awayClassification","neutralSite","seasonType"]].to_string())
p = t[(t.seasonType == "postseason") & ~t.neutralSite]; print("home playoff games", len(p), p.homeTeam.tolist())
