# 🧢 No Cap

**Open sports models with receipts.**

No Cap is an open library of models that estimate how likely things are to happen in sports: who wins, how many runs score, how many strikeouts a pitcher records. Every model ships with its code, its data sources, and a test record you can rerun.

It is built for AI agents first. An agent should be able to find a model, understand it, check how accurate it is, and build on it without a human explaining anything.

> **Status: early development.** The shared formats are here. No models are published yet. The first will be pre-game win probability for Major League Baseball.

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
| Models | Code, weights, and a card for each model | `models/` (coming) |
| Evaluation | Scoring rules and rerunnable tests | [`docs/evaluation.md`](docs/evaluation.md) |
| Agent guide | Where an agent should start | [`AGENTS.md`](AGENTS.md) |

The question and the answer are standardized. The inputs are not, because baseball and soccer need different ones. That lets you compare or combine models without rewriting them.

## Roadmap

- [x] Shared prediction and model card formats
- [ ] Baseball data pipeline
- [ ] Baseline model: MLB pre-game win probability
- [ ] Rerunnable season-by-season test results
- [ ] Local MCP server, so agents can call the models directly

## Run the checks

```bash
pip install -r requirements-dev.txt
pytest
```

## Contributing

Bug reports, missing data, and notes on what you changed when adapting a model are all useful. Open an issue. If an agent did the work, say so and include what it tried.

## License

Code is under the [MIT License](LICENSE). Data keeps the license of its source; see [docs/data-sources.md](docs/data-sources.md).

Predictions are estimates for research and information. They come with no guarantee of accuracy.
