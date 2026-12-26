"""Temporary: pretend to run each morning Dec 1-20 using TODAY's ratings. Tests the plumbing, not accuracy."""
import json,sys,pandas as pd
from datetime import datetime,timezone,timedelta
from nocap.cbb import data,record
R=json.load(open(sys.argv[1])); s=data.read_schedule(2027); L=[]
for d in range(1,21):
    now=datetime(2026,12,d,14,tzinfo=timezone.utc); q=s.copy(); st=pd.to_datetime(q.startDate,utc=True); q.loc[(q.status=='final')&(st>now),'status']='scheduled'
    L.append(record.predict_upcoming(q,R,now))
S=pd.concat(L); m=record.summarize(S,s[pd.to_datetime(s.startDate,utc=True)<datetime(2026,12,21,tzinfo=timezone.utc)],datetime.now(timezone.utc))
def say(*a): print("::notice::"+" ".join(map(str,a)))
say(json.dumps(m)); st=pd.to_datetime(s.startDate,utc=True)
say("statuses",s.status.value_counts().to_dict(),"past but still scheduled",int(((s.status=='scheduled')&(st<datetime.now(timezone.utc))).sum()),"TBD upcoming",int(((s.status=='scheduled')&s.startTimeTbd.fillna(False).astype(bool)).sum()),"TBD hours",pd.to_datetime(s.startDate[s.startTimeTbd.fillna(False).astype(bool)],utc=True).dt.hour.value_counts().head(3).to_dict(),"games by day next week",st[(s.status=='scheduled')].dt.tz_convert('America/New_York').dt.date.value_counts().sort_index().head(8).to_dict())
