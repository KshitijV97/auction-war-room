---
title: IPL Stage 1 Player Valuation - Plan
type: feat
date: 2026-12-06
topic: stage1-valuation
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-brainstorm
execution: code
---

# IPL Stage 1 Player Valuation - Plan

## Goal Capsule

- **Objective:** Before the 2027 Mini Auction (Dec 16, 2026), every player in an auction pool has an estimate of what he will contribute next IPL season and what that is worth in lakh, with intervals and an honest verdict on whether the estimate beats a naive one.
- **Product authority:** The repo owner (the user running the auction analysis). This plan covers milestone M2 only. The 2026 backtest (M4), the bid-ceiling allocation engine (M5) and the 2027 ceilings sheet (M6) are separate work and not active scope.
- **Means:** Expected fantasy points per season built from ball-by-ball T20 data, converted to lakh by a market rate (KTD1, KTD4, KTD5).
- **Execution profile:** About four working days (R21). Data ingest and player matching first, then the target and baseline, then the model, then FMV.
- **Stop conditions:** Stop and ask before each web download, as in M1 and M3. Stop if any step reads the 2026 IPL season as a target, or the 2026 auction's prices, before M4 is recorded (R6).
- **Who finishes:** `ce-plan` adds the how. `ce-work` (or another coding agent working from this branch) builds it. The user approves each download and reviews the evaluation report.
- **Open blockers:** None.

---

## Product Contract

### Summary

A Stage 1 valuation that predicts each auction-pool player's next IPL season in fantasy points: expected points per match times expected matches played, with intervals. It learns from IPL, men's T20Is, the Syed Mushtaq Ali Trophy and the major overseas T20 leagues, using only matches played before each auction's date. A points-to-lakh rate fitted on the 2023 to 2025 auctions turns points into a Fair Market Value (FMV).

### Problem Frame

M5's allocation engine maximises the summed value of a squad and turns that into a bid ceiling per player, and M4 is meant to report the FMV delta (price paid minus FMV). Both need a value per player that is independent of what the market paid. The repo has none. M3's market model predicts price, buyer and P(sold) from market-visible facts only, and its price model did not beat a base-price-band baseline (`reports/market-model-baseline.md`).

Mini-auction pools are dominated by uncapped Indians and overseas players, many with little or no IPL history. A valuation built on IPL matches alone would leave much of the pool unvalued, so the data has to reach domestic and overseas T20 cricket. The deadline is tight: M4, M5 and M6 still follow this work before Dec 16.

### Key Decisions

- KTD1. **Impact is fantasy points, not WAR or runs above average.** A fixed public scoring table is computable from ball-by-ball data and comparable across batters, bowlers and all-rounders without a replacement-level model. Governs R7, R8. (session-settled: user-approved — chosen over WAR and phase-adjusted runs above average: concrete, role-comparable and buildable inside the time box)
- KTD2. **Data covers IPL, T20Is, SMAT and the major overseas leagues.** Mini-auction pools need domestic and overseas history to be valued at all. Governs R1, R3. (session-settled: user-approved — chosen over IPL + T20Is + SMAT and IPL only: coverage of the pool outweighs the extra ingest and matching)
- KTD3. **The bar is beating a last-season baseline in every held-out season.** Mirrors M3's verdict rule, so M5 knows whether to trust the model or fall back. Governs R13, R14, R15. (session-settled: user-approved — chosen over a fixed Spearman threshold and report-only)
- KTD4. **FMV lives in M2.** M4 should freeze and score, not design a conversion, and M5 should read a lakh figure directly. Governs R11, R12. (session-settled: user-approved — chosen over deferring the conversion to M4 or M5)
- KTD5. **Value is per season, not per match.** A player who rarely gets picked is worth less than a regular of the same per-match quality. Governs R8, R13. (session-settled: user-approved — chosen over per-match points with selection left to M5)
- KTD6. **Players with no usable history get a flagged role prior.** Every pool player gets a value, so M5 can still bid on uncapped unknowns, and the flag shows the value is a prior. Governs R10. (session-settled: user-approved — chosen over excluding them and a hand-maintained match list)
- KTD7. **About four days, cutting leagues before anything else.** Leaves roughly six days for M4, M5 and M6. Governs R21. (session-settled: user-approved — chosen over a three-day baseline-grade build and a six-day full-scope build)
- KTD8. **The model family is planning's choice.** The spec's gradient-boosted models are a suggestion, not a requirement. A simpler model that clears R14 is acceptable.

### Requirements

**Data and player identity**

- R1. Ingest ball-by-ball data for the IPL, men's T20Is, the Syed Mushtaq Ali Trophy and the major overseas T20 leagues (BBL, PSL, CPL, SA20, ILT20, The Hundred, Vitality Blast, MLC).
- R2. Every auction-pool player in 2023, 2024, 2025, 2026 and the 2027 pool when it exists is linked to his ball-by-ball identity where one exists. The match rate per year is reported, and every unmatched player is listed.
- R3. Performances from different competitions are put on a common scale with a per-competition strength adjustment, estimated from data rather than set by hand.
- R4. Every data source records where it came from, and each web download is approved by the user before it runs.

**Leakage**

- R5. A valuation made for an auction uses only matches completed before that auction's date.
- R6. The 2026 IPL season is never used as a training or evaluation target, and the 2026 auction's prices are never used to fit the FMV rate, until M4's single test has been run and recorded. After that, the valuation used for 2027 is refit once with 2026 included, and no 2026 result changes any earlier choice.

**Impact target**

- R7. Fantasy points are computed with one fixed public T20 scoring table, recorded in the repo and applied unchanged to every season and competition.
- R8. A player's season value is expected points per match times expected matches played in the next IPL season. Each component is predicted separately and can be reported on its own.

**Predictions**

- R9. For each player in an auction pool, M2 gives expected matches, expected points per match, and expected season points with 0.1, 0.5 and 0.9 quantiles.
- R10. A player with no usable ball-by-ball history, or whose identity cannot be matched, gets the average season points of comparable past newcomers (same role, Indian or overseas, same base-price band) with wide intervals, and his row is flagged as having no history.
- R11. For each player in an auction pool, M2 gives an FMV in lakh with an interval, from a points-to-lakh rate fitted on 2023 to 2025 sold players' prices against M2's own pre-auction predictions for them.
- R12. M5 and M4 can obtain all of R9 to R11 for any auction pool, including the 2027 pool, through one interface.

**Evaluation**

- R13. The model is scored on the 2023, 2024 and 2025 IPL seasons, each with features cut at that season's auction date. The scored players are everyone in an IPL squad that season. A squad player who plays no match counts as zero season points. Players in no squad are not scored.
- R14. The metric is Spearman rank correlation between predicted and realised season points. The model is usable by M5 only if it beats the baseline in every one of the three held-out seasons.
- R15. The baseline is last IPL season's points, else the player's career average across competitions after strength adjustment, else the role prior of R10.
- R16. Each component of R8 is also reported against its own naive counterpart, so a failure can be traced to per-match quality or to playing time.
- R17. The report states row counts per season and the share of scored players valued from a prior (R10), and it reproduces byte for byte from a fresh run, as M3's report does.
- R18. If the model does not clear R14, M2 still ships, and its interface (R12) serves the baseline instead, with the verdict recorded.

**Integration with M3**

- R19. M2's season points can fill the impact place M3 reserved (M3 plan R7) without changing M3's data build.
- R20. M2 does not change any M3 verdict.

**Delivery**

- R21. The first complete M2, meaning R1 to R20 with a reduced league set if needed, ships in about four working days. If it runs late, the smaller overseas leagues are dropped first (keeping IPL, T20Is, SMAT, BBL, PSL and SA20), and any tuning loop is skipped. The verdict of R14 still decides what M5 uses.

### Acceptance Examples

- AE1. **Covers R5.** Given the 2024 auction was held in December 2023, when valuing a player for it, then a SMAT match he played in January 2024 is not in his features.
- AE2. **Covers R13.** Given a player bought in the 2024 auction who sat on the bench all season, when the 2024 season is scored, then he is scored with zero season points. A registered player who went unsold and joined no squad is not scored.
- AE3. **Covers R10.** Given an uncapped Indian all-rounder at a 30 lakh base with no matched ball-by-ball history, then his season points are the average for past uncapped Indian all-rounder newcomers in that base-price band, his intervals are wider than those of matched players, and his row is flagged.
- AE4. **Covers R6.** Given M4 has not recorded its result, when any step asks for the 2026 IPL season as a target or for 2026 auction prices, then it refuses and names R6.
- AE5. **Covers R14, R18.** Given the model beats the baseline on 2023 and 2025 but not on 2024, then the verdict is not usable and the interface serves the baseline.

### Scope Boundaries

- The 2026 backtest, FMV delta report and calibration (M4) are out of scope. M2 supplies the FMV that M4 scores.
- Bid ceilings, the ILP and Monte Carlo rollouts (M5) are out of scope.
- Phase-of-play adjustment (powerplay, middle, death), WAR and runs above average are deferred.
- Injury history, international availability windows and news-driven adjustments are deferred.
- Women's cricket, first-class and List A data are out of scope.
- Changing M3's models or features is out of scope (R20).
- A hand-maintained name-mapping file is deferred unless matching needs it to clear R2's reporting (see Outstanding Questions).

### Dependencies / Assumptions

- Cricsheet publishes ball-by-ball data for every competition in R1 and a people register with cross-source identifiers. Not yet verified for each competition; no Cricsheet data is in the repo today.
- The fantasy scoring table is the standard IPL T20 fantasy points system current in 2026. The exact table is pinned during planning.
- M3's pre-auction datasets for 2023 to 2025 (`data/2023` to `data/2025`) and 2026 (`data/2026`) supply the auction pools, base prices, roles and sold prices.
- Squad membership for each season comes from M3's datasets (sold players) plus each team's retained players, which planning must source.

### Outstanding Questions

**Deferred to Planning**

- How far back training seasons go, given the Impact Player rule from 2023 changed who plays and how many points they score.
- Whether the 2025 mega auction is fitted with its own FMV rate, pooled with the mini auctions behind a flag, or left out of the rate.
- How the strength adjustment of R3 is estimated, for example from players who appear in both a competition and the IPL.
- How expected matches is modelled, for example from recent selection rate, overseas competition within the squad and role.
- Where retained players for each season's squad list come from (R13).
- Whether name matching needs a small hand-checked mapping file to keep the unmatched list short.

### Sources / Research

- `ipl_auction_system_specification.md` sections 3, 5, 7 and 8.1 (FMV delta, phase-of-play note, the Stage 1 valuation engine).
- `docs/plans/2026-12-06-1837-feat-market-model-baseline-plan.md` (M3: verdict rule, 2026 guard, reserved impact place).
- `reports/market-model-baseline.md` (M3 results: price model not usable, buyer usable, P(sold) not evaluable).
- `src/auction/market/features.py` (pre-auction inputs; `TeamRow.impact_score` placeholder).
