# Market model baseline: leave-one-auction-out evaluation

Each fold holds out one auction and trains on the others. 2026 is held out for M4 and is never fitted or scored here. The 2025 fold is a mega auction and is a diagnostic, not part of any verdict.

## Data

| Year | Type | Sold rows | Pool rows | Floor list | Pool is shortlist | Capped status reliable |
|---|---|---|---|---|---|---|
| 2023 | mini | 80 | 402 | no | yes | no |
| 2024 | mini | 72 | 332 | no | yes | no |
| 2025 | mega | 182 | 575 | no | yes | no |

## Verdicts

- **Price quantiles**: not usable beyond its baseline. The model does not beat the baseline on pinball in both the 2023 and 2024 folds.
- **Price quantiles, hurdle model**: not usable beyond its baseline. The model does not beat the baseline on pinball in both the 2023 and 2024 folds.
- **Price quantiles used by M5**: the base-price-band baseline.
- **Buyer**: usable by M5. The model beats its baseline on log_loss in both the 2023 and 2024 folds.
- **P(sold)**: usable by M5. The model beats its baseline on log_loss in both the 2023 and 2024 folds.

## Price quantiles

Scored on sold players. Target is log(price / base price); pinball loss is averaged over the 0.1, 0.5 and 0.9 quantiles in those units. coverage_80 is the share of sold players whose log ratio falls inside the 0.1 to 0.9 band (target 0.8). Baseline: empirical quantiles within base-price bands.

| Test year | Trained on | Rows | pinball (model / baseline) | coverage_80 (model / baseline) |
|---|---|---|---|---|
| 2023 | 2024, 2025 | 80 | 0.192 / 0.169 | 0.938 / 0.912 |
| 2024 | 2023, 2025 | 72 | 0.267 / 0.272 | 0.778 / 0.764 |
| 2025 (diagnostic) | 2023, 2024 | 182 | 0.197 / 0.192 | 0.973 / 0.945 |

Without 2025 (2023 and 2024 folds only):

| Test year | Trained on | Rows | pinball (model / baseline) | coverage_80 (model / baseline) |
|---|---|---|---|---|
| 2023 | 2024 | 80 | 0.216 / 0.193 | 0.925 / 0.963 |
| 2024 | 2023 | 72 | 0.278 / 0.278 | 0.792 / 0.764 |

## Price quantiles, hurdle model

Same target, folds and baseline as above. The model has two parts: a logistic fit of the chance a player sells at exactly base price, from base-price band, overseas, mega and role; then the above-base ratios within the player's band. Quantile t is base price when that chance is at least t, otherwise the (t - p) / (1 - p) quantile of the above-base ratios.

| Test year | Trained on | Rows | pinball (model / baseline) | coverage_80 (model / baseline) |
|---|---|---|---|---|
| 2023 | 2024, 2025 | 80 | 0.172 / 0.169 | 0.875 / 0.912 |
| 2024 | 2023, 2025 | 72 | 0.272 / 0.272 | 0.736 / 0.764 |
| 2025 (diagnostic) | 2023, 2024 | 182 | 0.195 / 0.192 | 0.951 / 0.945 |

Without 2025 (2023 and 2024 folds only):

| Test year | Trained on | Rows | pinball (model / baseline) | coverage_80 (model / baseline) |
|---|---|---|---|---|
| 2023 | 2024 | 80 | 0.206 / 0.193 | 0.938 / 0.963 |
| 2024 | 2023 | 72 | 0.264 / 0.278 | 0.750 / 0.764 |

## Buyer

Scored on sold players. Probabilities are over teams that could legally buy at base price from the pre-auction snapshot. Baseline: uniform over those teams. log_loss for ten equal teams is 2.303.

| Test year | Trained on | Rows | log_loss (model / baseline) | top3_hit (model / baseline) |
|---|---|---|---|---|
| 2023 | 2024, 2025 | 80 | 2.285 / 2.303 | 0.362 / 0.237 |
| 2024 | 2023, 2025 | 72 | 2.285 / 2.303 | 0.375 / 0.319 |
| 2025 (diagnostic) | 2023, 2024 | 182 | 2.294 / 2.303 | 0.335 / 0.324 |

Without 2025 (2023 and 2024 folds only):

| Test year | Trained on | Rows | log_loss (model / baseline) | top3_hit (model / baseline) |
|---|---|---|---|---|
| 2023 | 2024 | 80 | 2.288 / 2.303 | 0.362 / 0.237 |
| 2024 | 2023 | 72 | 2.287 / 2.303 | 0.375 / 0.319 |

## P(sold)

Target is P(sold | shortlisted): every player in the auction pool, which is the published shortlist (see each year's meta.json). A shortlisted player who never comes up counts as unsold. Baseline: sale rate within base-price bands.

| Test year | Trained on | Rows | log_loss (model / baseline) | brier (model / baseline) |
|---|---|---|---|---|
| 2023 | 2024, 2025 | 402 | 0.472 / 0.490 | 0.148 / 0.156 |
| 2024 | 2023, 2025 | 332 | 0.476 / 0.492 | 0.151 / 0.157 |
| 2025 (diagnostic) | 2023, 2024 | 575 | 0.558 / 0.603 | 0.186 / 0.203 |

Without 2025:

| Test year | Trained on | Rows | log_loss (model / baseline) | brier (model / baseline) |
|---|---|---|---|---|
| 2023 | 2024 | 402 | 0.468 / 0.480 | 0.148 / 0.152 |
| 2024 | 2023 | 332 | 0.481 / 0.489 | 0.153 / 0.156 |

## Reading the numbers

Row counts are small (one auction is 70 to 180 sold players), so a fold's score and coverage move by several points with a handful of players. Treat differences smaller than that as noise. A verdict says only that the model beat its baseline in both folds, not by how much; read the gap in the table.
