import json,collections
from nocap.cbb import data
from nocap.cbb.predictor import predict_game
r=json.load(open('ratings/cbb-roster-ratings.json')); u=r['upcoming']
import os; print(len(u), u[0]['starts_at'], u[-1]['starts_at'], os.path.getsize('ratings/cbb-roster-ratings.json'))
g=data.read_schedule(2027); s=g[g.status=='scheduled']; print([c for c in g.columns if 'start' in c.lower() or 'tbd' in c.lower()], {c:s[c].value_counts().to_dict() for c in g.columns if 'tbd' in c.lower()})
print(collections.Counter(collections.Counter(frozenset((x['home'],x['away'])) for x in u).values()))
ids={t['id'] for t in r['teams']}; print([x for x in u if not {x['home'],x['away']}<=ids])
p=predict_game('San Diego State','UCLA',ratings=r); print(p['event']['event_id'],p['event']['starts_at'],p['outcomes'],[x for x in u if not x['time_set']][:3])
bad=0
for x in u:
    p=predict_game(x['away'],x['home'],ratings=r); bad+=p['event']['participants'][0]['id']!=x['home'] or bool(p['warnings'])
print('games that did not come back clean', bad)
