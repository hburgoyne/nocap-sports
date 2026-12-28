import urllib.request,json
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"nocap-sports"}),timeout=60).read()
fs=json.loads(get("https://data.mendeley.com/public-api/datasets/5mygfmbjsj/files?folder_id=root&version=1"))
print([(f["filename"],f["content_details"]["size"]) for f in fs])
try: b=get(fs[0]["content_details"]["download_url"]); print("OK",len(b),b[:200])
except Exception as e: print(repr(e))
