# Which models run, and when they retire

Every model has one status, set in [status.json](../nocap/models/status.json).

| Status | Meaning | Runs in the live record |
|---|---|---|
| **primary** | The one our tools answer with. One per sport and question | Yes |
| **proposed** | Passed our tests, and is competing to become primary | Yes, up to 5 per sport |
| **deprecated** | No longer recommended. Its entry says why and since when | Until `runs_until`, then no |
| **baseline** | The simple yardstick every model must beat | Always |

Every sport has a live record in season. The first began on December 27, 2026, so none has enough games yet to judge a model by.

## Reviews

We change a primary, or retire a proposed model, only at a review: on February 1 and after each sport's season. Checking every day would sooner or later reward a lucky model.

"Clearly better" and "clearly worse" mean that the 95% interval on the log loss difference, on the same games, does not include zero.

## Becoming proposed

Beat the baseline on past seasons, and include a model card and an experiment log. See [add a model](add-a-model.md).

## Becoming primary

The model's 80% ranges must hold up in our tests, and it must clearly beat the current primary in one of two ways:

1. **On past seasons nobody has used,** scored once. College basketball's 2024-2026, the NBA's 2023-2026, the NFL's 2022-2026, college football's 2023-2025, the NHL's 2023-2026, tennis's 2023-2026, and baseball's 2015-2026 are now used up.
2. **In the live record,** over at least 1,000 games that both models predicted.

Similar models take a long time to separate. A full college season is about 3,400 games, which gives a margin of error of about 2.4 thousandths of log loss either way.

## Retiring

- **A proposed model that is clearly worse** than the primary retires at the next review.
- **A proposed model still tied after two seasons** retires too. A tie does not earn the extra code.
- **A replaced primary** runs through the end of that season, so the two can be compared, and then stops.
- **At once, without a review:** broken code, lost rights to the data, or the author's request.

Nothing is erased. The code, card, scores, and reason stay public, and a retired model can come back as a new version.

## Changing a status

Edit `status.json` in a pull request, with the date and the reason. A new primary also needs its ratings file named in `.github/workflows/daily.yml`.
