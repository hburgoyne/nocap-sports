import urllib.request,json,io,pandas as pd
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"nocap-sports"}),timeout=60).read()
for f in json.loads(get("https://data.mendeley.com/public-api/datasets/5mygfmbjsj/files?folder_id=root&version=1")):
    if f["filename"].split("_")[0] in ("mlb","nba","ncaab","nfl"):
        d=pd.read_csv(io.BytesIO(get(f["content_details"]["download_url"]))); print(f["filename"],f["content_details"]["download_url"],d.shape,d.columns.tolist()); print(d.iloc[[0,1,-1]].to_string()); print(sorted(d.home_team.unique())[:35]); print(d.isna().sum().to_dict(), d.date_utc.str[:7].value_counts().sort_index().to_dict() if "date_utc" in d else "")
