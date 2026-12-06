---
title: IPL Auction Market Model Baseline - Plan
type: feat
date: 2026-12-06
topic: market-model-baseline
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-brainstorm
execution: code
---

# IPL Auction Market Model Baseline - Plan

## Goal Capsule

- **Objective:** Before the 2027 Mini Auction (Dec 16, 2026), the repo can say, for any player on the floor, how likely he is to sell, what he is likely to sell for, and which team is likely to buy him, with an honest account of how much those predictions can be trusted.
- **Product authority:** The repo owner (the user running the auction analysis). This plan covers milestone M3 only. Player valuation (M2), the 2026 backtest (M4) and bid-ceiling optimization (M5) are separate work and not active scope.
- **Execution profile:** Data build first, then the model, evaluated by leaving one auction out at a time.
- **Stop conditions:** Stop and ask before each web download, as in M1. Stop if any dataset field has no recorded source. Stop if any step reads 2026 rows for fitting, tuning or model selection before M4 is recorded (R3).
- **Who finishes:** `ce-plan` then `ce-work`. The user approves each download and reviews the evaluation results.
- **Open blockers:** None.

---

## Product Contract

### Summary

A market model trained on the 2023 and 2024 mini auctions plus the 2025 mega auction, with a mega-versus-mini flag. For each player on the floor it predicts P(sold), price quantiles at 0.1, 0.5 and 0.9, and a probability for each of the ten teams to be the buyer. Inputs are market-visible facts only. Every result is scored by leaving one auction out at a time and reported against a baseline, with sample sizes stated.

### Problem Frame

M5 cannot turn predicted player value into bid ceilings without a view of how the market behaves: whether a player sells, roughly at what price, and which franchise is most likely to want him. Nothing in the repo models that. The only auction on hand is 2026, which is reserved as the M4 test, so any model must learn from earlier auctions that the repo does not yet hold.

The earlier data is thin. A mini auction has roughly 70 to 80 sold players, so three auctions give a few hundred rows at most. The model has to be built, and its claims limited, with that in mind.

### Requirements

**Data**

- R1. Build a dataset for each of 2023, 2024 and 2025 in the same shape as the 2026 dataset (sales, unsold, per-team starting purse and retained squad), tagged mini or mega.
- R2. Source each year's list of players actually brought to the floor, and cross-check it against the official sold list. A year whose floor list cannot be sourced is excluded from P(sold) only and the exclusion is recorded. If fewer than two of the three years have a sourced floor list, P(sold) is reported as not evaluable and the registered pool is not used in its place.
- R3. Rows from the 2026 auction are never used to fit, tune or choose between models until M4's single test has been run and recorded. After that, the model used for 2027 is refit once with 2026 included, and no 2026 result changes any earlier choice.
- R4. Every dataset field records its source, and each web download is approved by the user before it runs.

**Inputs**

- R5. A player's inputs are limited to base price, role, overseas or Indian, capped status and the mega-versus-mini flag. A team's inputs are its squad gaps (open roster slots) and purse going into the auction.
- R6. Nothing that became known after the auction date is used as an input.
- R7. The model leaves a named place for an impact score from M2. It is unused in M3 and adding it later requires no change to the data build.

**Predictions**

- R8. For each player on the floor, predict P(sold), defined as the probability of selling given the player is brought to the floor. M3 gives no P(sold) for a player not yet confirmed on the floor, and M5 handles that case itself.
- R9. For each player on the floor, predict price at the 0.1, 0.5 and 0.9 quantiles, conditional on the player selling.
- R10. For each player on the floor, predict a probability for each of the ten teams to be the buyer, conditional on the player selling, from squad gaps and purse going in.
- R11. M5 can obtain all three predictions for any list of players and any pre-auction team state, including the 2027 pool when it exists. The price and buyer predictions are conditional on sale and are returned for every player in the list, so no cutoff on P(sold) is needed.

**Evaluation**

- R12. Score every prediction type by leaving one auction out at a time across 2023, 2024 and 2025, reporting each held-out auction separately. P(sold) is scored only on years R2 does not exclude, and the report names the years behind each P(sold) score. The 2025 fold is reported as a diagnostic of how the model extrapolates to a mega auction, because no mega rows remain in training for that fold.
- R13. Report the same scores for a variant trained without the 2025 mega auction, scored on the 2023 and 2024 folds only, so the value of adding it is visible.
- R14. Compare each prediction type against a baseline that uses base price only, or for the team prediction a baseline that ignores player and squad detail.
- R15. Report the number of rows behind every score and, for the quantiles, how often held-out prices fell inside the predicted range.

**Delivery order**

- R16. If time runs short before the 2027 Mini Auction, the predictions are delivered in this order: price quantiles, then P(sold), then the team prediction.

### Acceptance Examples

- AE1. **Covers R2.** The 2024 floor list cannot be found. 2024 is dropped from P(sold) training and scoring, stays in the price and team parts, and the report says so.
- AE2. **Covers R3.** A cross-validation run is set up that would include 2026 as a fold before M4 is recorded. It is refused. After M4 is recorded, one refit including 2026 is allowed for the 2027 model.
- AE3. **Covers R12, R15.** Held out, the 2023 auction has about 70 priced sales. The 0.9 quantile coverage is reported with that count, so a reader can see how little a single auction can confirm.

### Success Criteria

- On the 2023 and 2024 held-out folds, each prediction type either beats its baseline or the report states plainly that it does not. The 2025 fold is a diagnostic and does not decide the verdict. A negative result on this little data is a valid outcome, not a failure to hide.
- The 2026 rows are untouched until M4 has run, so M4 gets a clean test.
- M5 can call the predictions without knowing how they were built.

### Key Decisions

- **Train on the 2023 and 2024 mini auctions, plus the 2025 mega with a mega-versus-mini flag.** Minis match 2026 and 2027 in rules and price behaviour, but two auctions are too few to train on alone. (session-settled: user-directed — chosen over minis only: a third auction matters at 70 to 80 rows each, and R13 shows what it adds.) Governs R1, R5, R13.
- **Score P(sold) on players brought to the floor, not everyone registered.** (session-settled: user-directed — chosen over using the full registered pool with a shortlist proxy, and over dropping P(sold): the registered pool mostly measures who got shortlisted.) Governs R2, R8.
- **Use market-visible inputs only, with an open slot for M2.** (session-settled: user-directed — chosen over adding recent-form stats now, and over base price only: avoids a leakage surface before M2 sets the leakage rules, and still lets the team prediction use squad gaps.) Governs R5, R6, R7.
- **The beat-the-baseline verdict rests on the 2023 and 2024 folds, and the 2025 fold is a diagnostic.** With one mega auction the mega flag cannot be learned when 2025 is held out. (session-settled: user-directed — chosen over judging all three folds equally.) Governs R12, R13.
- **P(sold) means P(sold given on the floor), and M5 uses it only for confirmed floor players.** (session-settled: user-directed — chosen over returning it for everyone with a caveat.) Governs R8.
- **Refit once with 2026 after M4 has run, for the 2027 model.** 2026 is the closest auction to 2027 in rules and purse. (session-settled: user-directed — chosen over keeping the 2023 to 2025 model for 2027.) Governs R3.
- **Price quantiles ship first, then P(sold), then the team prediction.** (session-settled: user-directed — chosen over P(sold) first, and over no ordering: M5 needs a price view most, and the team prediction needs the most sourcing.) Governs R16.
- **The team prediction uses each team's state going into the auction, not how purses drain during it.** No lot order is expected to exist for the earlier years, as with 2026. Governs R10.

### Scope Boundaries

**Deferred for later**

- Recent-form stats as inputs.
- Tracking auction state lot by lot, and the set-order inflation factor from spec section 7.5.
- Sourcing the 2026 floor list. It blocks scoring P(sold) in M4 and is needed before then.
- Using M2's impact score as an input.

**Outside this work**

- Any use of 2026 rows for fitting, tuning or model selection before M4 is recorded.
- Bid ceilings or squad selection (M5).

### Dependencies / Assumptions

- The official site serves sold, unsold and teams data for 2023, 2024 and 2025 in the same format as 2026. All three years returned data in a check on 2026-12-06; the field layout was not inspected.
- 2025 was a mega auction (November 2024). The 2023 and 2024 mini auctions are the only minis before 2026. Years follow the repo's convention, where "2026" is the auction held in December 2025.
- The official floor list is not confirmed available for any earlier year. The official auction-list PDF returned 403 for 2026, and the unsold feed holds the whole registered pool, not the floor.
- Each mini auction has roughly 70 to 80 sold players. This is unverified until the datasets are built.
- No lot order exists for the earlier years. This is unverified, and is assumed from the 2026 gap recorded in `data/2026/meta.json`.
- Each team's retained squad and purse going into 2023, 2024 and 2025 can be found from published sources. This is a second sourcing job per year.

### Outstanding Questions

**Deferred to Planning**

- What exactly the team-prediction baseline is, since R14 only says it ignores player and squad detail.
- Which published sources give the floor lists and the pre-auction squads, and whether any year lacks one.
- Which prediction method suits a few hundred rows, including whether price quantiles are fitted directly or derived.
- Whether price targets are scaled by base price or by the auction's total purse, since purses rise each year (the spec lists caps of 146, 151 and 157 Cr for 2025 to 2027) and unscaled quantiles would likely undercover.
- How many sales per team are enough before the team prediction counts as usable by M5.

### Sources / Research

- `ipl_auction_system_specification.md` section 7, targets 1, 2 and 4.
- `compound_engineering_plan.md`, M3 and M4.
- `data/2026/findings.md`, for the unsold-list and lot-order gaps.
- `data/2026/meta.json` and `scripts/build_2026_dataset.py`, for the dataset shape and sources to reproduce.
- `docs/plans/2026-12-05-1712-feat-auction-legality-engine-plan.md`, for the M1 conventions on sourcing and download approval that R4 carries forward.
