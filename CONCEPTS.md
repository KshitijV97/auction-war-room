# Concepts

Shared domain vocabulary for this project — entities, named processes, and status concepts with project-specific meaning. Seeded with core domain vocabulary, then accretes as ce-compound captures and refreshes learnings; direct edits are fine. Glossary only, not a spec or catch-all.

## Valuation

### Auction pool

Every player available in one auction, whether sold or unsold. Distinct from a squad, which is the roster a buyer assembles from the pool.

### Cricsheet id

The player identifier Cricsheet's register assigns to a person, used to attach ball-by-ball match history to an auction-pool player. It is a different namespace from the auction feed's own player identifier; a player has no Cricsheet id when no confident link exists.

### Season points

The fantasy points a player scores across one IPL season. Used both as the realised outcome of a past season and as the prediction for a future one.

### No-history prior

The season points assigned when a player has no usable ball-by-ball history or no matched identity: the average of comparable past newcomers with the same role, origin, and base-price band. Its interval comes from the prior group's own spread rather than the matched-player ratio method, and its row is flagged.

### Strength factor

A per-competition multiplier that puts match points on an IPL scale. Estimated from players who appear in both that competition and the IPL, rather than set by hand.

### FMV rate

The median price paid per predicted season point by sold players with history in earlier auctions. Converts predicted season points into lakh.

### Baseline

The substitute valuation served when the verdict is not usable: last IPL season's points if the player appeared, otherwise a strength-adjusted career rate times expected matches, otherwise the no-history prior. It carries its own quantiles and its own FMV rate so serving it never mixes the two models.

## Evaluation

### Verdict

The decision that the model is usable only when it beats the baseline's rank correlation in every held-out season. Otherwise the verdict is not usable and the interface serves the baseline.

### Backtest record

The single committed result of scoring the frozen pipeline on the 2026 auction. It is written once and never regenerated, and its existence is what lets 2026 be used for fitting while evaluation folds still refuse it.
