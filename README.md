# 🧢 No Cap

**Open sports models with receipts.**

No Cap is an open library of models that estimate how likely things are to happen in sports: who wins, how many runs score, how many strikeouts a pitcher records. Every model ships with its code, its data sources, and a test record you can rerun.

It is built for AI agents first. An agent should be able to find a model, understand it, check how accurate it is, and build on it without a human explaining anything.

> **Status: early development.** The first models are here: pre-game win probability for Major League Baseball. Ratings run through the end of the 2026 season and do not update daily yet.

## First results

Tested on 27,621 regular-season games from 2015 to 2026. Before each season, the models were refitted on earlier seasons only.

| Model | Log loss (lower is better) | Picked the winner |
|---|---|---|
| `mlb-runs-starters` (default) | **0.6769** | 57.3% |
| `mlb-ensemble` | 0.6771 | 57.4% |
| `mlb-team-elo` | 0.6793 | 56.7% |
| `mlb-home-rate` (baseline) | 0.6910 | 53.3% |

Baseball is hard to predict, so good models improve on the baseline by small amounts. The default model beat it in all 12 seasons, and its probabilities hold up: teams given about a 57% chance won about 57% of the time. The ensemble was no better than the default, and we publish that too.

Rerun it yourself with `python scripts/backtest.py --check`. Full numbers, including each season and the margins of error, are in [`results/`](results/mlb-win-probability.json).

## Try it

```bash
pip install -r requirements.txt
python -c "from nocap.mlb.predictor import predict_game; print(predict_game('LAN', 'SFN', '2027-04-01T19:10:00-07:00', home_starter='yamay001'))"
```

To connect an AI agent, use the local MCP server. Setup is in [AGENTS.md](AGENTS.md).

## What "with receipts" means

1. **Probabilities, not picks.** Models report how likely each outcome is.
2. **Tested on games the model has not seen.** Training data always comes before test data.
3. **Compared with simple baselines.** A model has to beat an easy guess to be worth using.
4. **Weaknesses are written down.** Every model card lists where the model does poorly.
5. **Results can be reproduced.** Published numbers come from a command anyone can run.

The full rules are in [docs/evaluation.md](docs/evaluation.md).

## How it fits together

| Part | What it does | Where |
|---|---|---|
| Prediction format | One shape for every prediction, in any sport | [`public/schema/prediction.schema.json`](public/schema/prediction.schema.json) |
| Model card format | What a model does, what it needs, and how accurate it is | [`public/schema/model-card.schema.json`](public/schema/model-card.schema.json) |
| Models | Weights and a card for each model | [`models/`](models/) |
| Code | Data, ratings, testing, and the MCP server | [`nocap/`](nocap/) |
| Evaluation | Scoring rules and rerunnable tests | [`docs/evaluation.md`](docs/evaluation.md) |
| Agent guide | Where an agent should start | [`AGENTS.md`](AGENTS.md) |
| Handoff | Current state, decisions, and next steps | [`HANDOFF.md`](HANDOFF.md) |

The question and the answer are standardized. The inputs are not, because baseball and soccer need different ones. That lets you compare or combine models without rewriting them.

## Roadmap

- [x] Shared prediction and model card formats
- [x] Baseball data pipeline
- [x] MLB pre-game win probability models
- [x] Rerunnable season-by-season test results
- [x] Local MCP server, so agents can call the models directly
- [ ] Ratings that update during the season
- [ ] A public record of predictions made before each game
- [ ] Player and team stats, such as runs and strikeouts

## Run the checks

```bash
pip install -r requirements-dev.txt
pytest
```

## Contributing

Bug reports, missing data, and notes on what you changed when adapting a model are all useful. Open an issue. If an agent did the work, say so and include what it tried.

## Data credit

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".

## License

Code is under the [MIT License](LICENSE). Data keeps the license of its source; see [docs/data-sources.md](docs/data-sources.md).

Predictions are estimates for research and information. They come with no guarantee of accuracy.
