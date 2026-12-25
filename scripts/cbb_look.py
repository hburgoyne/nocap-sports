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
    r=Ratings(st); out=np.empty((len(recs),2)); i=0; n=len(recs)
    while i<n:
        q=recs[i]; r.start_season(q['season'],c[q['season']],RET.get(q['season'],{})); r.move_to(q['day']); j=i
        while j<n and recs[j]['date']==q['date']: out[j]=r.compare(recs[j]['home'],recs[j]['away']); j+=1
        for k in range(i,j): r.update(recs[k]['home'],recs[k]['away'],recs[k]['at_home'],recs[k]['margin'])
        i=j
    return out
def nll(g,f,st,mask,each=False):
    v=st.noise+f[:,1]; e=g.margin.values-st.home*g.at_home.values-f[:,0]
    x=0.5*np.log(2*np.pi*v)+e*e/(2*v); return x if each else x[mask].mean()
OPT=dict(league=[0,2,4,8],summer=[8,12,15,20],drift=[.01,.02,.04,.08],keep=[.6,.7,.8,.9],continuity=[6,9,12],noise=[95,100,105],newcomer=[20,40,80],home=[3.25,3.5,3.75])
def main(games,test):
    tr=games[games.season<=2015].reset_index(drop=True); c=confs(games); rec=tr.to_dict('records'); m=(tr.season>=2008).values
    best=Settings(); 
    for rnd in range(2):
        for k,vs in OPT.items():
            L={v:nll(tr,run(rec,c,replace(best,**{k:v})),replace(best,**{k:v}),m) for v in vs}
            best=replace(best,**{k:min(L,key=L.get)})
        say("round",rnd,best,"nll",round(min(L.values()),5))
    f=run(rec,c,best); v=best.noise+f[:,1]; z=(tr.margin-best.home*tr.at_home-f[:,0])**2/v; same=tr.home_conference==tr.away_conference
    q=pd.qcut(f[m,1],5); t=pd.DataFrame(dict(v=f[m,1],z=z[m],e2=(z*v)[m],same=same[m])).groupby(q,observed=True).agg(v=('v','mean'),z2=('z','mean'),e2=('e2','mean'),same=('same','mean'),n=('v','size')).round(3)
    say("by size of error variance:",t.to_dict('records'))
    return best
if __name__=="__main__":
    t=time.time(); g=data.load_games(); say("games",len(g))
    for s in data.SEASONS[1:]: RET[s]=data.returning(s)
    say("returning: "+"; ".join(f"{s} n={len(r)} mean={np.mean(list(r.values())):.2f} sd={np.std(list(r.values())):.2f} zero={sum(v==0 for v in r.values())}" for s,r in RET.items() if r))
    say("years with none",[s for s,r in RET.items() if not r])
    main(g,False); say("secs",round(time.time()-t))
