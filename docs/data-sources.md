# Data sources

Record every source here before using it: what it is, its license, and any credit it requires.

We keep a private copy of every file our models have read ([why](../HANDOFF.md#the-archive-of-inputs)). The terms of our main private sources, BALLDONTLIE, CollegeBasketballData.com, and CollegeFootballData.com, allow this, even after a plan ends (read 2026-12-30).

## In use

### Retrosheet

- **Contents:** historical Major League Baseball game logs and play-by-play
- **Terms:** free to use, including commercially, if the statement below appears prominently ([notice](https://www.retrosheet.org/notice.txt))
- **Used for:** every MLB model, seasons 1995-2026
- **Where we get it:** the [Chadwick Bureau's public copy](https://github.com/chadwickbureau/retrosheet), pinned to one commit. Raw files are downloaded when needed, not stored in this repo. `data/retrosheet-manifest.json` holds their hashes
- **Derived files:** everything in `nocap/models/`

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".

### nflverse

- **Contents:** NFL schedules, scores, player stats, snap counts, rosters, depth charts, and injury reports
- **Terms:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): any use is allowed with credit ([repository](https://github.com/nflverse/nflverse-data), read 2026-12-28). It does not speak for the NFL, or for Pro Football Reference, where the snap counts come from
- **Used for:** the NFL models, seasons 1999-2026
- **Where we get it:** its GitHub releases, with no key
- **What we leave out:** its list of games also has betting odds. No model uses them. `scripts/odds.py` compares them with our predictions
- **Derived files:** `nocap/models/nfl-*`, and `nfl-ratings.json` on the `ratings` branch, which names each team's quarterbacks and missing players

### BALLDONTLIE

- **Contents:** NBA, NHL, and MLB schedules and scores, and NHL shots on goal. NHL games need a paid plan. NBA player box scores too, which need a paid plan. They decide what each player is worth. The current injury list, which needs the same plan, says who is out
- **Terms:** commercial use, model training, and derived products are allowed ([terms](https://www.balldontlie.io/terms.html), read 2026-12-27). It says it cannot grant rights on behalf of leagues or teams.
- **Used for:** the NBA model, seasons 2003-2027, the NHL model, seasons 2010-2027 (ours starts in 2010, and the archive in 2001), and baseball scores during a season, from 2027
- **What we publish:** ratings, predictions, and totals, plus, in each prediction, the names of the two teams' regulars who are out, with what each is worth. The whole injury list stays private. The terms allow showing data beside our own predictions. Raw files stay out of this repo.
- **Limits:** the free plan allows five requests a minute, so the first NBA download takes over an hour, and a baseball season takes about six minutes. It does not name probable pitchers or mark neutral sites
- **Derived files:** `nocap/models/nba-*` and `nhl-*`, and `nba-ratings.json`, `nhl-ratings.json`, and `mlb-ratings.json` on the `ratings` branch

### DunkAPI

- **Contents:** the current NBA injury list. Each day's starters and inactive players, which we read just before games. It also has official injury reports as they stood at any time since 2021-22, which we do not use yet
- **Terms:** commercial use, storage, model training, and selling predictions are allowed. Passing the data on as a dataset or feed is not ([terms](https://dunkapi.com/docs/usage-rights), read 2026-12-31). It says it is not affiliated with the NBA and names no source for each dataset
- **Used for:** the list of who is out, when BALLDONTLIE's fails
- **Limits:** the free plan has 500 credits a month, and a list costs two
- **Derived files:** none that we publish. The list it gives is private

### Puck API

- **Contents:** NHL schedules, scores, box scores with shots on goal and starting goalies, and a daily injury report. From the makers of DunkAPI
- **Terms:** commercial use, storage, model training, and showing data to users are allowed. Passing the data on as a dataset or feed is not. Data we stored may be used only internally once the account is closed, so keep the free account open while the model is live ([terms](https://puckapi.com/terms), [usage rights](https://puckapi.com/docs/usage-rights), read 2027-01-01). It says it combines public sources, is not a league partner, and does not list its sources
- **Used for:** filling in NHL results and shots that BALLDONTLIE is missing, and replacing it if it does not answer. We also keep its box scores and injury reports, which no model uses yet
- **Limits:** the free plan has 500 credits a month, and a daily run costs seven: five for the games and two for injuries. Box scores are free. It refreshes each day around 10:00 UTC
- **Derived files:** `nhl-ratings.json` on the `ratings` branch

### AcesAPI and SportsDataHQ

- **Contents:** ATP and WTA singles matches: schedules, set scores, and results, with the surface, round, and start time. Main draws since 2007, and qualifying since 2022. From the makers of Puck API and DunkAPI. SportsDataHQ is their one key for every sport, and serves the same tennis data. It also has opening and closing odds for Grand Slams since 2020, which only `scripts/odds.py` reads
- **Terms:** commercial use, storage, model training, and publishing predictions are allowed. Passing the data on as a dataset, feed, or API is not. Data we stored may be used only internally once the account is closed, so keep an account open while the models are live ([terms](https://acesapi.com/terms), [usage rights](https://acesapi.com/docs/usage-rights), read 2027-01-02). **The same terms cover both:** they name SportsDataHQ, "one account for every sport, at app.sportsdatahq.com", as one of their services. Its own copy of the page would not load for us, so we have read them only on AcesAPI's site (last updated 2026-12-07). Both are run by OWSH Unlimited LLC, which says it combines public websites, open datasets, and licensed providers, and is not a tour partner
- **Used for:** the tennis models, seasons 2007-2027
- **Where we get it:** SportsDataHQ first, with `SPORTSDATAHQ_API_KEY`, and AcesAPI with `ACES_API_KEY` if that does not answer. **They are one source,** so the second covers an outage of a site, not an error in the data
- **Limits:** SportsDataHQ gives 1,000 free credits a month, and AcesAPI 500. A full history cost 536, and a daily update costs four, about 120 a month. Each Grand Slam's odds cost about 17 for each tour. It says results arrive each day around 10:00 UTC
- **What it lacks:** Challenger and ITF events (it does have the WTA 125 ones), doubles, serve statistics, and a start time for most matches until the day before. Whether a listed time is exact or "not before", or when play really began, is not said. Nearly all end in a multiple of five minutes, and since 2023 few are on the hour (`python experiments/tennis.py atp starts`), so they look like real starts, rounded, but that is a guess. Match dates are in universal time, and the dates at the tournament are not given. A few rounds, about 0.5%, are dated before the ones that led to them, which `nocap/tennis/data.py` corrects
- **Derived files:** `nocap/models/atp-*` and `wta-*`, and `atp-ratings.json` and `wta-ratings.json` on the `ratings` branch, which also list the coming matches

### The Odds API

- **Contents:** final scores from the last three days. It sells betting odds too, which we do not read
- **Terms:** commercial use, storage, and model training are allowed. Passing the data on as a data product or feed is not ([terms](https://the-odds-api.com/terms-and-conditions.html), read 2026-12-31)
- **Used for:** NHL scores, when BALLDONTLIE and Puck API have no result for a game that is over
- **Limits:** the free plan has 500 credits a month, and a daily call costs two. It has no shots on goal
- **Derived files:** `nhl-ratings.json` on the `ratings` branch

### Realtime Sports API

- **Contents:** the current NBA injury list, with notes
- **Terms:** its FAQ allows commercial use, storage, model training, and selling predictions. Reselling the feed is not allowed ([terms](https://www.realtimesportsapi.com/terms), read 2026-12-31). It says it gathers public sources and has no league license. Its fields look like ESPN's, and ESPN's own terms do not allow our use, so this is a last resort
- **Used for:** the list of who is out, when BALLDONTLIE's and DunkAPI's both fail
- **Limits:** the free plan has 125 calls a month, and a list costs one
- **Derived files:** none that we publish. The list it gives is private

### CollegeBasketballData.com

- **Contents:** men's college basketball scores, rosters, player season totals, and betting odds, which only `scripts/odds.py` reads
- **Terms:** commercial use, model training, and publishing model weights and predictions are allowed. Republishing the data in bulk, or offering a substitute data service, is not ([terms](https://collegebasketballdata.com/terms), read 2026-12-25). Credit is optional
- **Used for:** the college basketball models, seasons 2005-2027
- **Where we get it:** its API, with a free key limited to 1,000 calls a month, which it shares with CollegeFootballData.com. A full history costs about 180 calls, and a daily update costs seven
- **Unknown:** we found no statement of where it gets its data
- **Derived files:** `nocap/models/cbb-*`, and `cbb-ratings.json` on the `ratings` branch, which also lists the coming week's games

> Data provided by CollegeBasketballData.com.

### CollegeFootballData.com

- **Contents:** college football schedules and scores, and betting odds, which only `scripts/odds.py` reads. From the makers of CollegeBasketballData.com
- **Terms:** commercial use, model training, private storage, and publishing model weights and predictions are allowed. What we stored may be kept after access ends. Republishing the data in bulk is not allowed ([terms](https://collegefootballdata.com/terms), read 2027-01-01). Credit is optional
- **Used for:** the college football models, seasons 2001-2026
- **Where we get it:** its API. One key and one limit of 1,000 free calls a month cover both college sites ([tiers](https://collegefootballdata.com/api-tiers)). A daily update costs two calls, about 60 a month beside basketball's 220. A full history costs 52. It refuses long bursts of calls, so `nocap/cfb/data.py` waits and tries again
- **Limits:** it does not say when a game is called off. The game only never finishes. It does not list a playoff game until both teams are known
- **Unknown:** we found no statement of where it gets its data
- **Derived files:** `nocap/models/cfb-*`, and `cfb-ratings.json` on the `ratings` branch, which also lists the coming week's games

> Data provided by CollegeFootballData.com.

### Closing odds vs results across 14 sports leagues

- **Contents:** closing win probabilities with the bookmaker's margin removed, by Edward Glush for Bet Better ([Mendeley Data](https://doi.org/10.17632/5mygfmbjsj.1), version 1)
- **Terms:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The author's own source is The Odds API. We have not checked that service's terms
- **Used for:** comparing our NBA, NHL, and MLB models with betting odds. No model uses it
- **Derived files:** none. We publish only the totals in [evaluation.md](evaluation.md)

## Before adding a source

- Does its license allow redistribution, or only use?
- Does it allow commercial use? If not, a model trained on it may not belong here.
- Can we tell when each value became known? Without that, it cannot be used in a fair test.
