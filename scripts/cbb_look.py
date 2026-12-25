"""Temporary: print aggregates from the finished test, and today's ratings summary."""
import json, pandas as pd, numpy as np
from nocap.catalog import MODELS_DIR
from nocap.cbb import data
r=json.loads((MODELS_DIR/'cbb-results.json').read_text())['models']
def say(*a): print("::notice::"+" ".join(map(str,a)),flush=True)
for n,e in r.items():
    say(n,e['overall'],'POST',e['postseason'],'MONTH',{k:(v['games'],v['log_loss'],v['accuracy']) for k,v in e['by_month'].items()},'SEASON',{k:v['log_loss'] for k,v in e['by_season'].items()})
d=r['cbb-team-ratings']; say('CAL',[(c['games'],c['predicted'],c['actual']) for c in d['calibration']]); say('CMP',d['comparisons'])
for q in d['by_how_well_known']: say(q)
say(d['uncertainty_test']); say(json.loads((MODELS_DIR/'cbb-team-ratings/weights.json').read_text()))
L=[]
for s in range(2016,2027):
    g=data.read_schedule(s); g=g[(g.status=='final')&(g.homePoints!=g.awayPoints)&g.homeTeamEloStart.notna()&g.awayTeamEloStart.notna()]
    y=g.homePoints>g.awayPoints; x=(g.homeTeamEloStart-g.awayTeamEloStart); L.append(pd.DataFrame(dict(s=s,x=x,h=~g.neutralSite.astype(bool),y=y)))
L=pd.concat(L); from nocap.stats import fit_logistic,expit
X=np.c_[L.h.astype(float),L.x/400]; b=fit_logistic(X,L.y); p=expit(X@b); say('provider Elo, fitted in-sample',len(L),b.round(3),'log loss',round(float(-(np.log(np.where(L.y,p,1-p))).mean()),5))
R=json.loads(open('ratings.json').read()); say(R['season'],R['results_through'],len(R['teams']),'bytes',len(json.dumps(R)))
t=sorted(R['teams'],key=lambda t:-t['rating']); say([(x['name'],x['rating']) for x in t[:20]]); say('names',sorted(x['name'] for x in t))
v=[R['covariance'][i][i] for i in range(len(t))]; say('var',np.percentile(v,[0,10,50,90,100]))
