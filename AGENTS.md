# Agent entry point

## Before M5 or 2027 bid-ceiling work

Read [the pre-M5 remediation gate](docs/plans/2026-12-07-pre-m5-remediation-plan.md) before changing the allocation engine, serving predictions, auction datasets, or public claims. Complete its P0 exit checks before treating current outputs as bid-ceiling inputs. Carry its P1 uncertainty fields into the M5 input contract.

The frozen 2026 record is historical evidence for the `m4-freeze` pipeline. Put any current-code 2026 diagnostic in a separate retrospective report with its training years and leakage limits. Keep `data/backtest/2026.json` and `reports/backtest-2026.md` unchanged.
