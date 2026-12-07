# 2026 backtest: the frozen pipeline on the 2026 auction

One scoring of the frozen market and valuation pipeline on the 2026 auction, written once. Nothing was fitted, tuned or chosen using these numbers.

## Data

- Frozen commit: `f2497c42d54357abdf21c60e5c436906865284fa` (tag `m4-freeze`)
- Run at: 2026-12-07T06:21:47Z
- Input files hashed: 30

## Headline predictors

Fixed from the committed verdicts before the run.

| Check | Headline |
|---|---|
| Price quantiles | model |
| Buyer probabilities | model |
| Season points | baseline |
| FMV | baseline |

## Price quantiles

Scored on 2026 sold players in the units of the market baseline report: log(price / base price). coverage_80 is the share inside the 0.1 to 0.9 band, below_10 the share under the 0.1 quantile, above_90 the share over the 0.9 quantile. Baseline: empirical quantiles within base-price bands.

Rows scored: 77.

| Metric | Model (headline) | Baseline |
|---|---|---|
| pinball | 0.242 | 0.213 |
| coverage_80 | 0.935 | 0.922 |
| below_10 | 0.000 | 0.000 |
| above_90 | 0.065 | 0.078 |

The headline (model) did not beat its comparison on 2026, by 0.029. Measured on pinball, lower is better.

## Buyer probabilities

Scored on 2026 sold players. Baseline: uniform over eligible teams.

Rows scored: 77.

| Metric | Model (headline) | Baseline |
|---|---|---|
| log_loss | 2.237 | 2.303 |
| top3_hit | 0.455 | 0.286 |

The headline (model) beat its comparison on 2026, by 0.066. Measured on log loss, lower is better.

## P(sold)

Not evaluable. No training year has a floor list.

## Season points

Stage-1 season points for the 2026 pool against the realised 2026 IPL season, scored as a verdict fold is scored. spearman is the rank correlation of the median prediction with realised points; coverage_80 is the share of players whose realised points fall inside the 0.1 to 0.9 interval.

Rows scored: 219.

| Metric | Model | Baseline (headline) |
|---|---|---|
| spearman | 0.583 | 0.545 |
| coverage_80 | 0.785 | 0.822 |

The headline (baseline) did not beat its comparison on 2026, by 0.037. Measured on Spearman, higher is better.

## FMV delta

Price minus FMV at the median for every sold 2026 player, using the baseline valuation. Players with no history are scored apart because their FMV comes from the role prior.

### Players with history

Rows scored: 40.

| Metric | Value |
|---|---|
| Median delta (lakh) | 23.224 |
| Median absolute delta (lakh) | 92.214 |
| Share of prices inside the FMV interval | 0.825 |

Most overpaid:

| Player | Price | FMV | Delta |
|---|---|---|---|
| Matheesha Pathirana | 1800.000 | 371.024 | 1428.976 |
| Liam Livingstone | 1300.000 | 243.739 | 1056.261 |
| Mustafizur Rahman | 920.000 | 102.912 | 817.088 |
| Rahul Chahar | 520.000 | 3.611 | 516.389 |
| Jason Holder | 700.000 | 219.163 | 480.837 |
| Venkatesh Iyer | 700.000 | 246.447 | 453.553 |
| Mangesh Yadav | 520.000 | 66.802 | 453.198 |
| Ravi Bishnoi | 720.000 | 278.043 | 441.957 |
| Josh Inglis | 860.000 | 473.033 | 386.967 |
| Ben Dwarshuis | 440.000 | 197.937 | 242.063 |

Most underpaid:

| Player | Price | FMV | Delta |
|---|---|---|---|
| Jordan Cox | 75.000 | 219.061 | -144.061 |
| Vignesh Puthur | 30.000 | 169.714 | -139.714 |
| Quinton De Kock | 100.000 | 226.587 | -126.587 |
| Tim Seifert | 150.000 | 246.772 | -96.772 |
| Prithvi Shaw | 75.000 | 157.858 | -82.858 |
| Naman Tiwari | 100.000 | 174.544 | -74.544 |
| Luke Wood | 75.000 | 144.254 | -69.254 |
| Rachin Ravindra | 200.000 | 266.307 | -66.307 |
| Atharva Ankolekar | 30.000 | 87.117 | -57.117 |
| Kuldeep Sen | 75.000 | 130.313 | -55.313 |

### Players with no history

Rows scored: 37.

| Metric | Value |
|---|---|
| Median delta (lakh) | -49.039 |
| Median absolute delta (lakh) | 49.039 |
| Share of prices inside the FMV interval | 0.838 |

Most overpaid:

| Player | Price | FMV | Delta |
|---|---|---|---|
| Cameron Green | 2520.000 | 472.131 | 2047.869 |
| Prashant Veer | 1420.000 | 19.286 | 1400.714 |
| Kartik Sharma | 1420.000 | 132.638 | 1287.362 |
| Auqib Dar | 840.000 | 19.286 | 820.714 |
| Tejasvi Singh | 300.000 | 27.804 | 272.196 |
| Salil Arora | 150.000 | 27.804 | 122.196 |
| Akshat Raghuwanshi | 220.000 | 132.638 | 87.362 |
| Wanindu Hasaranga | 200.000 | 114.976 | 85.024 |
| Ravi Singh | 95.000 | 27.804 | 67.196 |
| Aman Khan | 40.000 | 19.286 | 20.714 |

Most underpaid:

| Player | Price | FMV | Delta |
|---|---|---|---|
| Finn Allen | 200.000 | 472.131 | -272.131 |
| Danish Malewar | 30.000 | 132.638 | -102.638 |
| Sarthak Ranjan | 30.000 | 132.638 | -102.638 |
| Vihaan Malhotra | 30.000 | 132.638 | -102.638 |
| Sahil Parakh | 30.000 | 132.638 | -102.638 |
| Aman Rao Perala | 30.000 | 132.638 | -102.638 |
| Krains Fuletra | 30.000 | 79.040 | -49.039 |
| Praful Hinge | 30.000 | 79.040 | -49.039 |
| Amit Kumar | 30.000 | 79.040 | -49.039 |
| Shivang Kumar | 30.000 | 79.040 | -49.039 |

Sold players with no valuation row: 0.

## Reading the numbers

These are small samples: the 2026 auction has a few dozen to a few hundred scored rows per check, so gaps of a few hundredths can be noise. The 2026 purse is larger than the 2023 and 2024 purses the FMV rate was fitted on, and nothing corrects for that. The 2026 auction data was read by people during the M1 replay, so the hold-out is clean of fitting, not of human eyes.
