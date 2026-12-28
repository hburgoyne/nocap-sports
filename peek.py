"""temporary: choose settings on practice seasons by margin NLL"""
import sys, os
os.environ["OPENBLAS_NUM_THREADS"]="1"
sys.path.insert(0,"scripts")
import numpy as np
from dataclasses import replace
from multiprocessing import Pool
from basketball import parts
from nocap.basketball import backtest
data,about=parts("nba"); P=about.PRACTICE_SEASONS
G=data.load(range(data.FIRST_SEASON,max(P)+1))
games=G[0]; use=games.season.isin(P)
def nll(s):
    r,_=backtest.rate(*G,s); v=s.noise+r.variance; m=games.margin-s.home*games.at_home-r.gap
    return float(((np.log(v)+m**2/v)/2)[use].mean())
def say(*a): print("::notice::"+" ".join(map(str,a)),flush=True)
grid=dict(noise=[-10,10,-4,4],home=[-.5,.5,-.2,.2],drift=[.5,2,.75,1.33],keep=[-.1,.1,-.05,.05],summer=[.5,1.6,.75,1.25],home_games=[.5,2,4],home_memory=[-.2,.15],tired=[-.75,.75,-.3,.3])
if __name__=="__main__":
    say(len(games),games.groupby("season").size().to_dict())
    s=list(about.SETTINGS.values())[0]; best=nll(s); say("start",round(best,5))
    with Pool() as pool:
        for k in range(12):
            c=[]
            for key,steps in grid.items():
                for x in steps:
                    new=getattr(s,key)*x if key in("drift","summer","home_games") else getattr(s,key)+x
                    c.append(replace(s,**{key:round(new,4)}))
            c=[x for x in c if 0<x.keep<=1 and x.home_memory<=1 and x.tired>=0]
            v=pool.map(nll,c); i=int(np.argmin(v))
            if v[i]>best-1e-6: break
            # combine the best step for each key when that helps
            by={}
            for x,l in zip(c,v):
                for key in grid:
                    if getattr(x,key)!=getattr(s,key) and l<best and l<by.get(key,(9e9,))[0]: by[key]=(l,getattr(x,key))
            both=replace(s,**{key:val for key,(_,val) in by.items()}); lb=nll(both)
            s,best=(both,lb) if lb<v[i] else (c[i],v[i]); say(k,round(best,5),{key:getattr(s,key) for key in grid})
    say("each step away:",{(key,getattr(x,key)):round((l-best)*1000,3) for x,l in zip(c,v) for key in grid if getattr(x,key)!=getattr(s,key)})
