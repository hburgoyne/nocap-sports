"""temporary: score our model by season, regular season and all games"""
import sys
sys.path.insert(0,"scripts")
from basketball import parts
from nocap.basketball import backtest
from nocap.scoring import score, log_loss
import numpy as np
data,about=parts("nba"); G=data.load(range(data.FIRST_SEASON,2027)); games=G[0]
s=about.SETTINGS["nba-team-ratings"]; r,_=backtest.rate(*G,s); t,_=backtest.walk_forward(games,r,list(range(2008,2027)),s.noise,about.FIT_SEASONS)
def show(n,x): print("::notice::",n,len(x),score(x.p,x.home_win))
reg=t[~t.postseason]
for y in range(2008,2027): show(f"regular {y}",reg[reg.season==y])
show("regular 2013-2023",reg[reg.season.between(2013,2023)]); show("all 2013-2023",t[t.season.between(2013,2023)]); show("regular 2023-2026",reg[reg.season>=2023]); show("regular 2024-2026",reg[reg.season>=2024])
for a,b in((2008,2020),(2013,2025),(2014,2026),(2010,2023)): show(f"regular {a}-{b}",reg[reg.season.between(a,b)])
x=reg[reg.season==2025]; l=log_loss(x.p,x.home_win); print("::notice:: se 2025",round(l.std()/len(x)**.5,4))
