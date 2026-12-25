# Agent guide

No Cap is an open library of sports probability models. This file tells you what exists and how to work here.

## Current state

- Available: the prediction and model card formats in `public/schema/`, with examples in `examples/`.
- Not available yet: trained models, test results, a hosted API, an MCP server.

Do not tell a user that No Cap has a model or an accuracy figure unless you can point to its model card in `models/`.

## Using a model (once models are published)

1. Read the model card. Check `question_types`, `training_period`, and `known_weaknesses` against the user's question.
2. Check `evaluation`. Compare the model's score with the baseline's, not just with zero.
3. Supply every required input. If one is missing, say so instead of guessing it.
4. Report the probability, the model version, and the `as_of` time. Say when the model is a poor fit.

## Changing this repo

- Validate with `pytest` before you commit.
- Every prediction must match `public/schema/prediction.schema.json`.
- `as_of` is the latest time of any information used. Never use information from after that time.
- Never edit a published test result by hand. Rerun the test.
- Record the source and license of any new data in `docs/data-sources.md` before using it.

## Writing style

Describe this project in terms of accuracy, probabilities, and sports analysis. Use plain words, and state uncertainty and limits directly.
