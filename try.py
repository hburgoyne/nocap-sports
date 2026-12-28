import sys; sys.path.insert(0,'scripts')
import odds, pandas as pd
from nocap.mlb import data
from nocap.mlb.predictor import TEAMS
t,_=odds.mlb(); g=data.load_games(); g=g[g.season==2026]
d=pd.read_csv('data/raw/mlb/closing.csv'); d['dated']=pd.to_datetime(d.date_utc); d=d[d.dated<'2026-09-28']
g=g.assign(h=g.home.map(TEAMS),a=g.away.map(TEAMS),played=pd.to_datetime(g.date.astype(str)))
print('study rows',len(d),'our games',len(g),'dup rows',d.duplicated(['home_team','away_team','home_score','away_score','date_utc']).sum())
m=d.reset_index().merge(g,left_on=['home_team','away_team'],right_on=['h','a']); m['late']=(m.dated-m.played).dt.days
near=m[m.late.isin([0,1])]; print('rows with a game by date',near['index'].nunique())
same=near[(near.home_score==near.home_runs)&(near.away_score==near.away_runs)]; print('and same score',same['index'].nunique(), same.late.value_counts().to_dict())
anyd=m[(m.home_score==m.home_runs)&(m.away_score==m.away_runs)]; print('same score any date',anyd['index'].nunique(),anyd.late.value_counts().head(8).to_dict())
miss=d[~d.index.isin(same['index'])]; x=near[near['index'].isin(miss.index)]; print(len(miss)); print(x[['date_utc','date','home_team','away_team','home_score','away_score','home_runs','away_runs']].head(12).to_string()); print(miss.date_utc.str[:7].value_counts().to_dict())
z=t.assign(c=t.closing.notna()); print(z.groupby(z.date//100%100).c.mean().round(2).to_dict())
