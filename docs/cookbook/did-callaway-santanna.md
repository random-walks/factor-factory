# DiD — Callaway-Sant'Anna

Callaway & Sant'Anna (2021) decompose the ATT into cohort- and time-specific pieces (the ATT(g,t) matrix), side-stepping the TWFE forbidden-comparisons bias under staggered rollout.

```python
from factor_factory.engines.did import estimate

results = estimate(
    panel,
    methods=("cs",),
    control_group="never_treated",  # or "not_yet_treated" (the default)
    cluster="borough",              # optional; default clusters by unit
)
print(results.summary_table())
```

## When to use CS

- **Staggered treatment timing** — the headline use-case
- Multiple cohorts treated at different dates
- Heterogeneity across cohorts plausible

## Control groups

- `"never_treated"` — units never receiving the treatment. Preferred when such units exist.
- `"not_yet_treated"` — units treated in the future serve as controls for earlier cohorts. Use when never-treated units don't exist.

## Aggregation

The `cs` adapter reports the `"simple"` aggregation: the average of
ATT(g,t) over post-treatment cells, weighted by cohort size. For the
event-study aggregation (average of the post-treatment event-time
effects), use `methods=("sa",)`, which keeps the full event-time curve
in `result.meta["event_study_curve"]`.

## Caveats (per current adapter)

- Standard errors: with `cluster=None` or `"unit_id"` the SE is the upstream analytic influence-function SE, which is clustered at the unit level. Any other column (constant within unit) gives a cluster-robust SE from the influence function summed within clusters. Versions before 1.1.0 ignored `cluster=` here. See [DiD standard errors](did-standard-errors.md).
- `period_kind ∉ {"timestamp", "integer"}` is rejected — float / ordinal periods aren't supported by the upstream.

## References

- Callaway, B., & Sant'Anna, P. H. C. (2021). Difference-in-differences with multiple time periods. *Journal of Econometrics*, 225(2), 200–230. https://doi.org/10.1016/j.jeconom.2020.12.001
- Reference implementation: [`differences`](https://github.com/bernardodionisi/differences)
