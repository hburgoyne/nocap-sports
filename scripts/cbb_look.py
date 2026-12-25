"""Temporary: tune on 2008-2015 and print scores."""
import sys, time
from dataclasses import replace
import numpy as np, pandas as pd
from nocap.cbb import data
from nocap.cbb.ratings import Ratings, Settings
def say(*a): print("::notice::"+" ".join(map(str,a)),flush=True)
def confs(g):
    return {s:{**dict(zip(p.away,p.away_conference)),**dict(zip(p.home,p.home_conference))} for s,p in g.groupby('season')}
RET={}
def run(recs,c,st):
    r=Ratings(st); out=np.empty((len(recs),3)); i=0; n=len(recs)
    while i<n:
        d=recs[i]['date']; r.start_season(recs[i]['season'],c[recs[i]['season']],RET.get(recs[i]['season'],{})); j=i
        while j<n and recs[j]['date']==d:
            f=r.features(recs[j]['home'],recs[j]['away'],recs[j]['day']); out[j]=f['gap'],f['home_variance'],f['away_variance']; j+=1
        for k in range(i,j): r.update(recs[k])
        i=j
    return out
def nll(g,f,st,mask):
    v=st.noise+f[:,1]+f[:,2]; e=g.margin.values-st.home*g.at_home.values-f[:,0]
    return (0.5*np.log(2*np.pi*v)+e*e/(2*v))[mask].mean()
OPT=dict(noise=[90,100,110,120,130],home=[2.5,3,3.5,4],drift=[0,.01,.02,.05,.1,.2],keep=[.6,.7,.8,.9,1],summer=[5,10,15,20,30,40],newcomer=[20,40,60,100],continuity=[0,3,6,9,12,15],turnover=[0,5,10,20,30,40])
def main(games,test):
    tr=games[games.season<=2015].reset_index(drop=True); c=confs(games); rec=tr.to_dict('records'); m=(tr.season>=2008).values
    best=Settings(); 
    for rnd in range(3):
        for k,vs in OPT.items():
            L={v:nll(tr,run(rec,c,replace(best,**{k:v})),replace(best,**{k:v}),m) for v in vs}
            best=replace(best,**{k:min(L,key=L.get)})
        say("round",rnd,best,"nll",round(min(L.values()),5))
    b=replace(best,continuity=0,turnover=0); say("same without continuity",round(nll(tr,run(rec,c,b),b,m),5))
    return best
if __name__=="__main__":
    t=time.time(); g=data.load_games(); say("games",len(g))
    for s in data.SEASONS[1:]: RET[s]=data.returning(s)
    say("returning: "+"; ".join(f"{s} n={len(r)} mean={np.mean(list(r.values())):.2f} sd={np.std(list(r.values())):.2f} zero={sum(v==0 for v in r.values())}" for s,r in RET.items() if r))
    say("years with none",[s for s,r in RET.items() if not r])
    main(g,False); say("secs",round(time.time()-t))
