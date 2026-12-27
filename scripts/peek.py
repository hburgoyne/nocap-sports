import json, sys
import numpy as np, pandas as pd
sys.path.insert(0,'scripts')
from backtest_cbb import load
from nocap.cbb import data
from nocap.cbb.ratings import Ratings
LAST=2023
def say(*a): print("::notice::"+" ".join(map(str,a)))
games,conf,ret=load(range(2005,LAST+1))
R={}; r=Ratings()
for (s,d),t in games.groupby(["season","day"]):
    if r.season is not None and s!=r.season: R[r.season]=dict(zip(r.index,r.rating.copy()))
    r.start_season(s,conf[s],ret.get(s,{})); r.move_to(d)
    for g in zip(t.home,t.away,t.at_home,t.margin): r.update(*g)
R[r.season]=dict(zip(r.index,r.rating.copy()))
rows=[]
for s in range(2008,LAST+1):
    was=R[s-1]; mean=np.mean(list(was.values())); D=conf[s]
    mins=json.loads((data.RAW/f"{s-1}-minutes.json").read_text())
    ros={t['teamId']:t['players'] for t in json.loads((data.RAW/f"{s}-rosters.json").read_text()) if t['teamId'] in D}
    rec={x['athleteId']:x['rating'] for x in json.loads((data.RAW/f"{s}-recruits.json").read_text()) if x.get('athleteId') and x.get('rating')}
    tot={}; ws={}; P={}
    for x in mins:
        m=x['minutes'] or 0; w=(x['winShares'] or {}).get('total') or 0
        tot[x['teamId']]=tot.get(x['teamId'],0)+m; ws[x['teamId']]=ws.get(x['teamId'],0)+w
        q=P.get(x['athleteId'])
        if m and (q is None or m>q['m']): P[x['athleteId']]=dict(m=m,w=w,p=x.get('PORPAG') or 0,t=x['teamId'],n=min(max(x.get('netRating') or 0,-60),60))
    cm={}
    for t in D:
        if t in was: cm.setdefault(D[t],[]).append(was[t])
    med=np.median([v for t,v in tot.items() if t in D])
    # each team's average player net rating, to judge a player beside his teammates
    tn={}
    for q in P.values(): a=tn.setdefault(q['t'],[0,0]); a[0]+=q['m']*q['n']; a[1]+=q['m']
    for t in D:
        if t not in was or t not in ros or not tot.get(t) or t not in R[s]: continue
        f=dict(season=s,y=R[s][t]-np.mean(list(R[s].values())),old=was[t]-mean,league=np.mean(cm[D[t]])-mean,back=0,back_ws=0,back_p=0,in_min=0,in_ws=0,in_p=0,in_gap=0,in_gap_rel=0,in_low=0,back_rel=0,rec=0,rec_n=0,rec_top=0,new=0,size=len(ros[t]))
        for x in ros[t]:
            q=P.get(x['id'])
            if q is None:
                f['new']+=1; v=rec.get(x['id'],0) or 0
                f['rec']+=v/100; f['rec_n']+=v>0; f['rec_top']+=max(v-90,0)/10; continue
            sh=q['m']/med; rel=(q['n']-tn[q['t']][0]/tn[q['t']][1])
            if q['t']==t: f['back']+=q['m']/tot[t]; f['back_ws']+=q['w']; f['back_p']+=q['p']; f['back_rel']+=sh*rel
            else:
                f['in_min']+=sh; f['in_ws']+=q['w']; f['in_p']+=q['p']
                o=was.get(q['t']); 
                if o is None: f['in_low']+=sh
                else: f['in_gap']+=sh*(o-was[t]); f['in_gap_rel']+=sh*rel
        f['gone_ws']=ws[t]-f['back_ws']
        f['has_rec']=len(rec)>0
        rows.append(f)
T=pd.DataFrame(rows); say(len(T),T.groupby('season')[['back','in_min','in_ws','in_low','rec_n','new','size']].mean().round(2).to_dict('index'))
sets={'now':['old','league','back'],
 '+in_min':['old','league','back','in_min'],
 '+in_min,gap':['old','league','back','in_min','in_gap'],
 '+in_min,gap,low':['old','league','back','in_min','in_gap','in_low'],
 '+gap,rel':['old','league','back','in_min','in_gap','in_low','in_gap_rel','back_rel'],
 'ws only':['old','league','back_ws','in_ws'],
 'ws gone':['old','league','gone_ws','in_ws'],
 'ws gone+in_gap':['old','league','gone_ws','in_ws','in_min','in_gap'],
 'porpag':['old','league','back_p','in_p'],
 'porpag+back':['old','league','back','back_p','in_p'],
 'porpag+back+gap':['old','league','back','back_p','in_p','in_min','in_gap','in_low'],
 'all+rec':['old','league','back','back_p','in_p','in_min','in_gap','in_low','rec','rec_top'],
 'now+rec':['old','league','back','rec','rec_top'],
 'all+ws+rec':['old','league','back','back_p','in_p','back_ws','in_ws','gone_ws','in_min','in_gap','in_low','rec','rec_top','rec_n','new']}
Z=T-0
cols=[c for c in T if c not in('season','has_rec')]
Z[cols]=T[cols]-T.groupby('season')[cols].transform('mean')
for name,x in sets.items():
    e=np.zeros(len(Z))
    for s in Z.season.unique():
        tr=Z.season!=s; b,*_=np.linalg.lstsq(Z.loc[tr,x],Z.loc[tr,'y'],rcond=None); e[~tr]=Z.loc[~tr,'y']-Z.loc[~tr,x]@b
    b,*_=np.linalg.lstsq(Z[x],Z.y,rcond=None)
    q=lambda m: round(float(np.sqrt((e[m]**2).mean())),3)
    say(name,'rmse 08-15',q(Z.season<=2015),'16-20',q(Z.season.between(2016,2020)),'21-23',q(Z.season>=2021),dict(zip(x,b.round(2))))
