import json, os, io, urllib.request, collections
import pandas as pd
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=60).read()
os.makedirs("m",exist_ok=True)
for u in ("https://data.mendeley.com/public-api/datasets/5mygfmbjsj/files?folder_id=root&version=1","https://data.mendeley.com/public-api/datasets/5mygfmbjsj/folders/1"):
    try: t=get(u); print(u,len(t)); print(t[:600])
    except Exception as e: print(u,repr(e))
try:
    fs=json.loads(get("https://data.mendeley.com/public-api/datasets/5mygfmbjsj/files?folder_id=root&version=1"))
    dirs=json.loads(get("https://data.mendeley.com/public-api/datasets/5mygfmbjsj/folders/1"))
    for d in dirs: fs+=json.loads(get(f"https://data.mendeley.com/public-api/datasets/5mygfmbjsj/files?folder_id={d['id']}&version=1"))
    for f in fs:
        b=get(f["content_details"]["download_url"]); print("FILE",f["filename"],len(b)); open("m/"+f["filename"],"wb").write(b)
        if f["filename"].endswith(".csv"):
            d=pd.read_csv(io.BytesIO(b)); print(d.shape,d.columns.tolist()); print(d.head(2).to_string()); 
        elif f["filename"].lower().endswith((".md",".txt")): print(b.decode()[:5000])
except Exception as e: print(repr(e))
from nocap.cbb import data
for s in (2014,2016,2019,2022,2024,2026):
    try: rows=data._get("lines",season=s)
    except Exception as e: print(s,type(e).__name__); continue
    if s==2014: print("fields",sorted(rows[0]),sorted((rows[0].get("lines") or [{}])[0]))
    p=collections.Counter(); ml=sp=0
    for r in rows:
        L=r.get("lines") or []; p.update(l.get("provider") for l in L); ml+=any(l.get("homeMoneyline") and l.get("awayMoneyline") for l in L); sp+=any(l.get("spread") is not None for l in L)
    print(s,"games",len(rows),"with moneyline",ml,"with spread",sp,dict(p))
