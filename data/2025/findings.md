# 2025 mega auction dataset: findings

Built by `scripts/build_market_datasets.py` from the official iplt20.com feeds in `data/raw/2025/`.

## What was cross-checked

- 182 sold rows; every price is at or above base. Each team's starting purse minus its auction spend equals the feed's final purse. This holds by construction, because the starting purse is derived as final purse plus spend (the feed publishes no pre-auction purse). The check that is not circular: every starting purse lies within the year's total purse.
- Retained count is the feed's squad size minus players bought; retained overseas is the feed's overseas count minus overseas bought. Neither is negative for any team. The overseas figure is read as a squad count, not a cap: the 2025 values vary by team and agree with known retentions (for example CSK), but 2023 and 2024 are all 8 or close, so those two years rest on the same reading without an independent check.

## What was not available

- **No floor list.** The unsold feed holds 393 registered players, the whole pool and not only those brought to the floor. The Wikipedia personnel-changes page lists sold players only. `floor_available` is false.
- **No lot order.** The feed's lot and set numbers are all 1, so `seq` is feed order.
- **Capped status is unreliable.** Against the Wikipedia table it matched on 82 of 182 sold players and agreed on 77; disagreements: 5 (4 feed-capped/wiki-uncapped, 1 the reverse). Both directions appear, so the feed value is neither the auction-date status nor today's. `capped_reliable` is false and the market model leaves capped status out.
- One 2023 row (Shivam Singh) carries a base price of 0 in the feed; the builder uses the year's lowest slab.
- Rule values for squad minimum, overseas cap and the increment ladder are carried over from 2026 as assumptions. The market model does not replay these auctions.
