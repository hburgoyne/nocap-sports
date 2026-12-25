"""Temporary: aggregate data checks only. Never prints a game."""
import json
import pandas as pd
from nocap.cbb import data
data.download()
rows=[]
for s in data.SEASONS:
    g=pd.DataFrame(json.loads((data.RAW/f"{s}.json").read_text()))
    if g.empty: rows.append(f"{s} EMPTY"); continue
    f=g[g.status=="final"]; d1=f[f.homeConference.notna()&f.awayConference.notna()]
    n=pd.concat([d1.homeTeamId,d1.awayTeamId]).value_counts()
    m=d1.homePoints-d1.awayPoints; h=d1[~d1.neutralSite]
    key=d1.assign(d=d1.startDate.str[:10]).duplicated(["d","homeTeamId","awayTeamId"]).sum()
    rows.append(f"{s} all={len(g)} final={len(f)} both_conf={len(d1)} teams={len(n)} teams20+={(n>=20).sum()} neutral={d1.neutralSite.mean():.3f} homewin={(h.homePoints>h.awayPoints).mean():.3f} hmargin={(h.homePoints-h.awayPoints).mean():.2f} sd={m.std():.1f} ties={(m==0).sum()} nullpts={d1.homePoints.isna().sum()} dup={key} tbd={d1.startTimeTbd.mean():.3f} post={(d1.seasonType=='postseason').sum()}")
rows.append("types "+json.dumps(g.seasonType.value_counts().to_dict())+json.dumps(g.gameType.fillna('null').value_counts().to_dict())+" confs="+str(d1.homeConference.nunique()))
for i in range(0,len(rows),6): print("::notice::"+" | ".join(rows[i:i+6]))
