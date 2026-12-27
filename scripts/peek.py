import json
from nocap.cbb import data
data.RAW.mkdir(exist_ok=True,parents=True)
print("::notice:: season | transfers listed, share with no minutes that season | returners, same | new, same")
for s in range(2008,2028):
    f=data.RAW/f"{s}-minutes.json"
    if not f.exists(): f.write_text(json.dumps(data._get("stats/player/season",season=s)))
    now={x['athleteId'] for x in json.loads(f.read_text()) if x['minutes']}
    was={}
    for x in json.loads((data.RAW/f"{s-1}-minutes.json").read_text()):
        if x['minutes']: was[x['athleteId']]=x['teamId']
    D=set(data.read_teams(s)); c={'t':[0,0],'r':[0,0],'n':[0,0]}
    for t in json.loads((data.RAW/f"{s}-rosters.json").read_text()):
        if t['teamId'] in D:
            for p in t['players']:
                w=was.get(p['id']); k='n' if w is None else 'r' if w==t['teamId'] else 't'; c[k][0]+=1; c[k][1]+=p['id'] not in now
    print("::notice::",s,*(f"{n} {z/max(n,1):.2f}" for n,z in c.values()))
