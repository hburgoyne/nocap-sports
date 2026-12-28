import json,os,glob,csv
L=os.environ["LEAGUE"]; r=json.load(open(sorted(glob.glob("ratings/*.json"))[0 if L=="nba" else 0])); print(r["model"],r["updated_at"],r["results_through"],len(r["upcoming"]),os.path.getsize(sorted(glob.glob("ratings/*.json"))[0]))
t=sorted(r["teams"],key=lambda x:-x["rating"]); print([(x["name"],x["rating"],x["home_edge"],x["last_played"]) for x in t[:30]])
if L=="nba":
    from nocap.nba.predictor import predict_game
    for g in r["upcoming"][:12]:
        p=predict_game(g["away"],g["home"],ratings=r); o=p["outcomes"]; print(p["event"]["starts_at"],o[0]["outcome"],o[0]["probability"],o[0]["range_80"],"v",o[1]["outcome"],p["details"],p["warnings"])
    print(p["inputs"]); print(r["upcoming"][-1])
    f=sorted(glob.glob("record/nba/2027/*.csv"))[-1]; print(open(f).read().splitlines()[:4], len(open(f).read().splitlines()))
