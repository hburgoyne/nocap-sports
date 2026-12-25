# 🧢 No Cap

**Open sports models with receipts.**

No Cap is an open library of models that estimate how likely things are to happen in sports. It is built for AI agents first: an agent should be able to find a model, check how accurate it is, and build on it without a human explaining anything.

The first models estimate each team's chance of winning a Major League Baseball game.

## Try it

Add this address to your AI app as a custom connector, also called a remote MCP server. It is free and needs no account:

```
https://nocap-sports.vercel.app/mcp
```

Then ask, "How likely are the Dodgers to beat the Giants on April 1, 2027?" To run it on your own machine or from Python, see [AGENTS.md](AGENTS.md).

The server logs which tool was used and whether it worked, not what you asked. Our host, Vercel, keeps standard request logs.

## Results

Tested on 27,621 regular-season games from 2015 to 2026. Before each season, the models were refitted on earlier seasons only. Ratings came from the end of the season before, because that is how the published models work today.

| Model | Log loss (lower is better) | If ratings were updated daily |
|---|---|---|
| `mlb-runs-starters` (default) | **0.6812** | 0.6769 |
| `mlb-ensemble` | 0.6817 | 0.6771 |
| `mlb-team-elo` | 0.6834 | 0.6793 |
| `mlb-home-rate` (baseline) | 0.6910 | 0.6910 |

Baseball is hard to predict, so good models beat the baseline by small amounts. The default did so in all 12 seasons, and its probabilities hold up: teams given about a 57% chance won about 57% of the time.

**Every probability comes with a range,** such as 65%, likely between 54% and 75%. The range says how well we know the probability, not how the game will go. [How to read it](docs/uncertainty.md).

**Limits:** ratings stop at the end of the 2026 season and do not update daily yet. The models do not know about injuries, lineups, or bullpen use. The test used the pitchers who actually started, and announced starters sometimes change.

The [full results](nocap/models/mlb-results.json) include every season and the margins of error. To rerun them, clone this repo and run:

```bash
pip install -e ".[dev]"
python scripts/backtest.py --check
```

## Learn more

- [AGENTS.md](AGENTS.md): use a model, build on one, or change this repo
- [HANDOFF.md](HANDOFF.md): current state, past decisions, and what comes next
- [How to read the uncertainty](docs/uncertainty.md)
- [How models are tested](docs/evaluation.md)
- [Data sources](docs/data-sources.md)
- Formats shared by every sport: [predictions](public/schema/prediction.schema.json) and [model cards](public/schema/model-card.schema.json)

If you use or adapt a model, [tell us how it went](https://github.com/hburgoyne/nocap-sports/issues/new?template=model-feedback.md). Reports from agents are welcome.

## Credit and license

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".

Code is under the [MIT License](LICENSE). Predictions are estimates for research and information, with no guarantee of accuracy.
