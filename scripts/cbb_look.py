"""Temporary checks."""
import json, numpy as np, pandas as pd
from dataclasses import replace
from nocap.cbb import backtest, data
from nocap.cbb.ratings import Settings
from nocap.scoring import score
import sys; sys.path.insert(0,'scripts')
from backtest_cbb import load, TEST_SEASONS
def say(*a): print("::notice::"+" ".join(map(str,a)),flush=True)
S=Settings(); g,c,ret=load(range(2005,2028)); r,R=backtest.rate(g,c,ret,S)
nm={t:v['name'] for t,v in data.read_teams(2027).items()}; inv={v:k for k,v in nm.items()}
for name in ['Illinois','Houston','Duke']:
    t=inv[name]; q=g[(g.season==2027)&((g.home==t)|(g.away==t))]; sg=np.where(q.home==t,1,-1)
    say(name,'returning',round(ret[2027].get(t,-1),2),'mean',round(np.mean(list(ret[2027].values())),2),'n',len(ret[2027]),'preseason-ish first gap',round(float(sg[0]*r.loc[q.index[0],'gap']),1),'games',len(q),'margins minus expected',[int(x) for x in sg*(q.margin-3.5*q.at_home-r.loc[q.index,'gap'])],'opp',[nm[o] for o in np.where(q.home==t,q.away,q.home)])
v=pd.Series(ret[2027]); say('ret2027 pct',v.quantile([0,.1,.5,.9,1]).round(2).tolist())
say('biggest margins by season',g.groupby('season').margin.agg(lambda m:m.abs().max()).to_dict())
te=g[g.season.between(2016,2026)]
def line(label,ret2,st):
    r2,_=backtest.rate(g,c,ret2,st); t,_=backtest.walk_forward(g,r2,TEST_SEASONS,st.noise); nov=t.date//100%100==11
    say(label,score(t['cbb-team-ratings'],t.home_win)['log_loss'],'Nov',score(t['cbb-team-ratings'][nov],t.home_win[nov])['log_loss'])
line('published',ret,S); line('no rosters',ret,replace(S,continuity=0.0))
# leak check: change every result from Feb 1 2024 on; earlier expectations must not move
g2=g.copy(); late=(g2.date>=20240201); g2.loc[late,'margin']*=-1; r3,_=backtest.rate(g2,c,ret,S)
b=(g.date<=20240201); say('leak check, earlier games changed:',int((~np.isclose(r.gap[b],r3.gap[b])).sum()))
