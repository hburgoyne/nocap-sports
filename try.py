import sys; sys.path.insert(0,'scripts')
import urllib.request,io,pandas as pd,numpy as np
import odds
from nocap.scoring import score,compare
t,s=odds.by_ratings('cbb')
r=urllib.request.Request("https://data.mendeley.com/public-files/datasets/5mygfmbjsj/files/2a432693-2967-4899-a424-16f813288087/file_downloaded",headers={"User-Agent":"nocap-sports"})
d=pd.read_csv(io.BytesIO(urllib.request.urlopen(r).read())); d['day']=pd.to_datetime(d.date_utc)
t=t[t.season==2025].copy(); t['played']=pd.to_datetime(t.date.astype(str))
m=t.reset_index(drop=True).reset_index().merge(d.rename(columns={'home_score':'home_points','away_score':'away_points'})[['day','home_points','away_points','home_no_vig_close_prob','n_books']],on=['home_points','away_points'])
m=m[(m.day-m.played).dt.days.isin([0,1])]; m=m[(m.home_no_vig_close_prob-m.closing).abs().lt(.35)|m.closing.isna()].drop_duplicates('index',keep=False); print('matched',len(m),'of',len(d))
c=m[m.closing.notna()]; print('both',len(c),'mean abs diff',round((c.closing-c.home_no_vig_close_prob).abs().mean(),4),'corr',round(np.corrcoef(c.closing,c.home_no_vig_close_prob)[0,1],4))
for k in ('ours','closing','home_no_vig_close_prob'): print(k,score(c[k],c.home_win))
print(compare(c,'home_no_vig_close_prob','closing'))
# books by season
import json
for y in (2024,2025,2026):
    rows=json.loads((odds.importlib.import_module if False else __import__('nocap.cbb.data',fromlist=['RAW'])).RAW.joinpath(f'{y}-lines.json').read_text())
    L=[(g['gameId'],l.get('provider'),l.get('homeMoneyline'),l.get('awayMoneyline'),l.get('spread'),l.get('spreadOpen')) for g in rows for l in g['lines'] or ()]
    L=pd.DataFrame(L,columns=['g','p','h','a','s','o']); ok=L.dropna(subset=['h','a']); mg=odds.implied(ok.h)+odds.implied(ok.a)
    print(y,L.p.value_counts().to_dict(),'both prices',len(ok),'margin ok',round(mg.between(1,1.15).mean(),3),'median margin',round(mg.median(),3),'spread differs from open',round((L.s!=L.o)[L.o.notna()].mean(),3))
