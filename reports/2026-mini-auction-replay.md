# Replay report: 2026 auction

## Summary

- Sales replayed: 369
- Root-cause violations: 0
- Follow-on violations: 0
- Data problems: 0
- Checks left UNKNOWN: 0
- Purse cross-check questions: 0
- Row order is lot order: no (order-dependent results are estimates)

## Root-cause violations

None.

## Follow-on violations

None.

## Data problems

None.

## Final state per team

| Team | Purse | Squad | Overseas | Data problems |
|---|---|---|---|---|
| CSK | ₹2.40 Cr | 25 | 8 | 0 |
| DC | ₹0.35 Cr | 25 | 8 | 0 |
| GT | ₹1.95 Cr | 25 | 7 | 0 |
| KKR | ₹0.45 Cr | 25 | 8 | 0 |
| LSG | ₹4.55 Cr | 25 | 7 | 0 |
| MI | ₹0.55 Cr | 25 | 8 | 0 |
| PBKS | ₹3.50 Cr | 25 | 8 | 0 |
| RCB | ₹0.25 Cr | 25 | 8 | 0 |
| RR | ₹2.65 Cr | 25 | 8 | 0 |
| SRH | ₹5.45 Cr | 25 | 8 | 0 |

## Tightest margins (estimates: row order is not lot order)

| Team | purse headroom | reserve slack | overseas slack | squad slack |
|---|---|---|---|---|
| CSK | ₹2.40 Cr (seq 119) | ₹2.40 Cr (seq 119) | 0 (seq 87) | 0 (seq 119) |
| DC | ₹0.35 Cr (seq 176) | ₹0.35 Cr (seq 176) | 0 (seq 99) | 0 (seq 176) |
| GT | ₹1.95 Cr (seq 170) | ₹1.95 Cr (seq 170) | 1 (seq 170) | 0 (seq 170) |
| KKR | ₹0.45 Cr (seq 322) | ₹0.45 Cr (seq 322) | 0 (seq 101) | 0 (seq 322) |
| LSG | ₹4.55 Cr (seq 115) | ₹4.55 Cr (seq 115) | 1 (seq 91) | 0 (seq 115) |
| MI | ₹0.55 Cr (seq 239) | ₹0.55 Cr (seq 239) | 0 (seq 17) | 0 (seq 239) |
| PBKS | ₹3.50 Cr (seq 212) | ₹3.50 Cr (seq 212) | 0 (seq 154) | 0 (seq 212) |
| RCB | ₹0.25 Cr (seq 313) | ₹0.25 Cr (seq 313) | 0 (seq 89) | 0 (seq 313) |
| RR | ₹2.65 Cr (seq 309) | ₹2.65 Cr (seq 309) | 0 (seq 98) | 0 (seq 309) |
| SRH | ₹5.45 Cr (seq 346) | ₹5.45 Cr (seq 346) | 0 (seq 346) | 0 (seq 346) |

## Purse cross-check questions

None.

## Rule values used (2026)

| Rule | Value | Source type | Source |
|---|---|---|---|
| purse_lakh | 12500 | secondary | Wikipedia, List of 2026 Indian Premier League personnel changes (₹125 Cr purse); spec §4 |
| squad_min | 18 | secondary | Wisden, IPL 2026 explainer (squad bounds); ipl_auction_system_specification.md §4 Hard Constraints |
| squad_max | 25 | secondary | Wisden, IPL 2026 explainer (squad bounds); ipl_auction_system_specification.md §4 Hard Constraints |
| overseas_cap | 8 | secondary | Wisden, IPL 2026 explainer (overseas cap); ipl_auction_system_specification.md §4 Hard Constraints |
| min_base_price_lakh | 30 | secondary | mumbaiindians.com, 2026 purse explainer (₹30 L lowest base-price slab) |
| increment_tiers | [0,100) +5L; [100,200) +10L; [200,∞) +20L | assumption | Inferred from the 2026 replay: all 77 official sold prices on iplt20.com (/api/bff/auction/2026/sold) are reachable from base price only with a +20L step at and above ₹2 Cr; the earlier +25L tier at ₹5 Cr (mykhel, IPL 2025 auction rules explainer) left 9 sold prices unreachable. Matches the older published +20L variant; no official rulebook found. See reports/2026-mini-auction-replay.md, Findings. |
| reserve_rule | min_base_price_per_open_slot | spec | ipl_auction_system_specification.md §4 Hard Constraints (Minimum Remaining Budget) |

## Findings

Replay of the 2026 Mini Auction: 77 sold rows, 292 unsold rows, ten teams. Dataset cross-checks passed: starting purses total ₹237.55 Cr, 77 sold (29 overseas, 38 uncapped, matching iplt20.com's overview), every team ends at 25 players, and every computed final purse equals the iplt20.com published purse (no purse-mismatch questions).

**First run, before correction: 9 violations, all R5 (increment ladder).** Classified as one rule error:

| Player | Buyer | Price | Base | Classification |
|---|---|---|---|---|
| Cameron Green | KKR | ₹25.20 Cr | ₹2.00 Cr | rule error |
| Ravi Bishnoi | RR | ₹7.20 Cr | ₹2.00 Cr | rule error |
| Rahul Chahar | CSK | ₹5.20 Cr | ₹1.00 Cr | rule error |
| Auqib Dar | DC | ₹8.40 Cr | ₹0.30 Cr | rule error |
| Prashant Veer | CSK | ₹14.20 Cr | ₹0.30 Cr | rule error |
| Kartik Sharma | CSK | ₹14.20 Cr | ₹0.30 Cr | rule error |
| Josh Inglis | LSG | ₹8.60 Cr | ₹2.00 Cr | rule error |
| Mustafizur Rahman | KKR | ₹9.20 Cr | ₹2.00 Cr | rule error |
| Mangesh Yadav | RCB | ₹5.20 Cr | ₹0.30 Cr | rule error |

Every one of these is reachable under a +20L step from ₹2 Cr upward, and none under the shipped +25L tier from ₹5 Cr. Not a data error (prices match the official sold list and Wikipedia) and not a real exception (nine unrelated sales across six teams). The ladder was corrected in `rules/2026.json` and `rules/2027.json` to +20L above ₹2 Cr, with source type `assumption` because no official rulebook was found: the evidence is the 77 official prices. The 2027 file carries the same ladder because no source shows it changing; the 2026 replay cannot confirm that. After the fix: 0 violations.

**What the replay did not test**
- **Reserve rule (R4):** every team finishes at 25 players, above the 18 minimum, so the reserve only matters mid-auction. Row order is the auction-list serial number, not the real lot order (accelerated rounds and re-entries are not captured), so margins and R4 results are estimates. The rule remains `spec`-sourced and unconfirmed.
- **Overseas cap (R3):** no team exceeded 8; CSK, DC, KKR, MI, PBKS, RCB, RR and SRH finish at exactly 8, so the cap was reached but not tested beyond it.
- **Unsold rows:** iplt20.com lists 292 unsold players (the registered pool minus sold), not the 79 the plan expected. The extra rows are players never brought to the floor, which cannot affect any check. The 79 who were on the floor cannot be isolated without the official auction list (PDF returned 403).
- **Minimum base price (₹30 L):** the lowest sold base price in the data is ₹30 L, consistent with it.
