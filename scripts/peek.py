import json,collections
from nocap.cbb import data
def say(*a): print("::notice::"+" ".join(map(str,a)))
for s in (2008,2015,2022,2026):
    m=json.loads((data.RAW/f"{s}-minutes.json").read_text()) if (data.RAW/f"{s}-minutes.json").exists() else []
    if m: say(s,'player rows',len(m),{k:round(sum(r.get(k) is not None for r in m)/len(m),2) for k in m[0]}, 'nested',{k:list(v) for k,v in m[0].items() if isinstance(v,dict)})
for s in (2010,2022,2027):
    r=json.loads((data.RAW/f"{s}-rosters.json").read_text()); p=[x for t in r for x in t['players']]
    say(s,'rosters',len(r),len(p),{k:round(sum(x.get(k) is not None for x in p)/len(p),2) for k in p[0]})
# do ids follow players across teams? share of roster players with minutes elsewhere the season before
for s in (2008,2012,2016,2019,2021,2022,2023,2024,2025,2026,2027):
    m=json.loads((data.RAW/f"{s-1}-minutes.json").read_text()); was={x['athleteId']:x['teamId'] for x in m if x['minutes']}
    r=json.loads((data.RAW/f"{s}-rosters.json").read_text()); D=set(data.read_teams(s)); a=b=c=0
    for t in r:
        if t['teamId'] not in D: continue
        for x in t['players']:
            w=was.get(x['id']); a+=w==t['teamId']; b+=w is not None and w!=t['teamId']; c+=w is None
    say(s,'same team',a,'from another team',b,'new',c)
