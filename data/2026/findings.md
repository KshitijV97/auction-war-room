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
