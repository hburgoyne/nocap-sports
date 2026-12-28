import json,collections
import pandas as pd
from nocap.nba import data
def say(*a): print("::notice::"+" ".join(map(str,a)),flush=True)
data.download([2027,2026,2003]); 
g=json.loads((data.RAW/"2027.json").read_text()); say(list(g[0])); say({k:v for k,v in g[-1].items() if k in('date','datetime','status','status_state','time','postseason','postponed','ist_stage')})
data.download(range(2003,2028))
names={}
for s in range(2003,2028):
    d=pd.DataFrame(json.loads((data.RAW/f"{s}.json").read_text())); f=d[d.status_state=='final'] if 'status_state' in d else d
    say(s,len(d),dict(collections.Counter(d.status_state)),'post',int(d.postseason.sum()),'tied',int((f.home_team_score==f.visitor_team_score).sum()),'zero',int((f.home_team_score==0).sum()),d.date.min(),d.date.max(),'dt null',round(d.datetime.isna().mean(),2),'dup',int(d.duplicated('id').sum()),int(d.assign(h=[t['id'] for t in d.home_team]).duplicated(['date','h']).sum()),'teams',len({t['id'] for t in d.home_team}),'homewin',round((f.home_team_score>f.visitor_team_score).mean(),3),'ist',dict(collections.Counter(d.ist_stage.dropna())))
    for t in d.home_team: names[t['id']]=(t['full_name'],t['conference'],t['division'])
say(names)
