# Replay report: 2026 auction

## Summary

- Sales replayed: 3
- Root-cause violations: 2
- Follow-on violations: 0
- Data problems: 1
- Checks left UNKNOWN: 1
- Purse cross-check questions: 1
- Row order is lot order: yes

## Root-cause violations

- **R1 purse** · CSK · Player 1 · seq 1: spend exceeds purse remaining (remaining_after=-₹0.50 Cr, price=₹2.00 Cr, purse_remaining=₹1.50 Cr)
- **R4 reserve** · CSK · Player 1 · seq 1: remaining purse cannot fill open slots at minimum base price (remaining_after=-₹0.50 Cr, needed=₹0.00 Cr)

## Follow-on violations

None.

## Data problems

- seq 2 · MI · Player 2: missing origin

## Final state per team

| Team | Purse | Squad | Overseas | Data problems |
|---|---|---|---|---|
| CSK | -₹0.50 Cr | 19 | 4 | 0 |
| DC | ₹50.00 Cr | 18 | 3 | 0 |
| GT | ₹50.00 Cr | 18 | 3 | 0 |
| KKR | ₹50.00 Cr | 18 | 3 | 0 |
| LSG | ₹50.00 Cr | 18 | 3 | 0 |
| MI | ₹49.00 Cr | 19 | 3+ (incomplete) | 1 |
| PBKS | ₹50.00 Cr | 18 | 3 | 0 |
| RCB | ₹50.00 Cr | 18 | 3 | 0 |
| RR | ₹50.00 Cr | 18 | 3 | 0 |
| SRH | ₹50.00 Cr | 18 | 3 | 0 |

## Tightest margins

| Team | purse headroom | reserve slack | overseas slack | squad slack |
|---|---|---|---|---|
| CSK | -₹0.50 Cr (seq 1) | -₹0.50 Cr (seq 1) | 4 (seq 1) | 6 (seq 1) |
| DC | ₹50.00 Cr (seq 0) | ₹50.00 Cr (seq 0) | 5 (seq 0) | 7 (seq 0) |
| GT | ₹50.00 Cr (seq 0) | ₹50.00 Cr (seq 0) | 5 (seq 0) | 7 (seq 0) |
| KKR | ₹50.00 Cr (seq 0) | ₹50.00 Cr (seq 0) | 5 (seq 0) | 7 (seq 0) |
| LSG | ₹50.00 Cr (seq 0) | ₹50.00 Cr (seq 0) | 5 (seq 0) | 7 (seq 0) |
| MI | ₹49.00 Cr (seq 2) | ₹49.00 Cr (seq 2) | 5 (seq 0) | 6 (seq 2) |
| PBKS | ₹50.00 Cr (seq 0) | ₹50.00 Cr (seq 0) | 5 (seq 0) | 7 (seq 0) |
| RCB | ₹50.00 Cr (seq 0) | ₹50.00 Cr (seq 0) | 5 (seq 0) | 7 (seq 0) |
| RR | ₹50.00 Cr (seq 0) | ₹50.00 Cr (seq 0) | 5 (seq 0) | 7 (seq 0) |
| SRH | ₹50.00 Cr (seq 0) | ₹50.00 Cr (seq 0) | 5 (seq 0) | 7 (seq 0) |

## Purse cross-check questions

- CSK: computed -₹0.50 Cr vs published ₹0.00 Cr

## Rule values used (2026)

| Rule | Value | Source type | Source |
|---|---|---|---|
| purse_lakh | 12500 | secondary | Wikipedia, List of 2026 Indian Premier League personnel changes (₹125 Cr purse); spec §4 |
| squad_min | 18 | secondary | Wisden, IPL 2026 explainer (squad bounds); ipl_auction_system_specification.md §4 Hard Constraints |
| squad_max | 25 | secondary | Wisden, IPL 2026 explainer (squad bounds); ipl_auction_system_specification.md §4 Hard Constraints |
| overseas_cap | 8 | secondary | Wisden, IPL 2026 explainer (overseas cap); ipl_auction_system_specification.md §4 Hard Constraints |
| min_base_price_lakh | 30 | secondary | mumbaiindians.com, 2026 purse explainer (₹30 L lowest base-price slab) |
| increment_tiers | [0,100) +5L; [100,200) +10L; [200,500) +20L; [500,∞) +25L | secondary | mykhel, IPL 2025 auction rules explainer (increment ladder) |
| reserve_rule | min_base_price_per_open_slot | spec | ipl_auction_system_specification.md §4 Hard Constraints (Minimum Remaining Budget) |
