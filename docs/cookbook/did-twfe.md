# DiD — Two-way fixed effects

Two-way fixed-effects (TWFE) DiD is the classic starting point. Under a single treatment event with homogeneous effects and parallel pre-trends, TWFE recovers the ATT unbiasedly.

```python
from datetime import date
from factor_factory.tidy import Panel, TreatmentEvent
from factor_factory.engines.did import estimate

panel = Panel.from_records(
    records,
    dimension="community_district",
    freq="ME",
    treatment_events=(TreatmentEvent(
        name="rat_pilot",
        treated_units=("MN-01", "MN-02"),
        treatment_date=date(2024, 6, 1),
        dimension="community_district",
    ),),
    outcome_col="complaint_count",
)

results = estimate(panel, methods=("twfe",), cluster="unit_id")
print(results.summary_table())
```

## When to use TWFE

- Single treatment event (one cohort, one timing)
- Homogeneous treatment effects assumed
- Parallel pre-trends verifiable

## When NOT to use TWFE

- **Staggered rollout** → use `methods=("cs",)` (Callaway-Sant'Anna), `("sa",)` (Sun-Abraham) or `("bjs",)` (Borusyak-Jaravel-Spiess). TWFE under staggered adoption has the Goodman-Bacon bias; forbidden comparisons contaminate the ATT.
- **Heterogeneous treatment effects across cohorts** → same as above.
- **Many treated units with heterogeneous trends** → Synthetic DiD (`factor_factory.engines.sdid`).

See the [Callaway-Sant'Anna cookbook](did-callaway-santanna.md) for the staggered-rollout pattern.

## Clustered standard errors

`cluster=None` (the default) gives heteroskedasticity-robust SEs, not clustered ones. Pass `cluster="unit_id"` to cluster by unit, `cluster="period"` to cluster by period, or any other panel column (e.g. `cluster="state"` in a county-level panel). Before 1.1.0, every non-`None` value clustered by unit, whatever column was named. See [DiD standard errors](did-standard-errors.md).

## References

- Goodman-Bacon, A. (2021). Difference-in-differences with variation in treatment timing. *Journal of Econometrics*, 225(2), 254–277.
