import json,os,urllib.request,urllib.error,time
def get(p):
    r=urllib.request.Request("https://api.balldontlie.io"+p,headers={"Authorization":os.environ["K"],"User-Agent":"nocap-sports"})
    try: return 200,json.load(urllib.request.urlopen(r,timeout=60))
    except urllib.error.HTTPError as e: return e.code,None
def shape(x,d=0):
    if isinstance(x,dict): return {k:shape(v,d+1) if d<2 else type(v).__name__ for k,v in x.items()}
    return [shape(x[0],d+1)] if isinstance(x,list) and x else type(x).__name__
for p in ("/mlb/v1/games?seasons[]=2026&per_page=1","/mlb/v1/games?seasons[]=2005&per_page=1","/mlb/v1/games?dates[]=2027-04-05&per_page=1","/mlb/v1/player_injuries?per_page=1","/mlb/v1/stats?per_page=1","/mlb/v1/lineups?per_page=1","/mlb/v1/players/active?per_page=1","/v1/player_injuries?per_page=1","/v1/players/active?per_page=1","/v1/players?per_page=1","/v1/stats?per_page=1","/v1/box_scores?date=2026-12-26","/nba/v1/lineups?per_page=1","/v1/lineups?per_page=1"):
    c,b=get(p); print(c,p, json.dumps(shape(b["data"][0] if b.get("data") else "empty"))[:1500] if b else ""); time.sleep(13)
