# DiD — standard errors and `cluster=`

Every DiD engine takes `cluster=`. It names a panel column, or the
`"unit_id"` / `"period"` index level, to cluster standard errors on.

```python
from factor_factory.engines.did import estimate

results = estimate(
    panel,
    methods=("twfe", "cs", "sa", "bjs"),
    cluster="community_district",
)
print(results.summary_table())
for r in results:
    print(r.method, r.diagnostics["cluster"], r.diagnostics.get("se_method"))
```

## What each engine computes

| Engine | `cluster=None` | `cluster="unit_id"` | `cluster="<column>"` |
|---|---|---|---|
| `twfe` | heteroskedasticity-robust (not clustered) | clustered by unit | one-way clustered on the column (`linearmodels`) |
| `bjs` | clustered by unit | clustered by unit | BJS (2024) Theorem 3 variance, clustered on the column |
| `cs` | unit-level influence function (upstream `differences`) | same | influence function summed within clusters, `G/(G-1)` correction |
| `sa` | unit-level influence function of the overall event-study ATT | same | influence function summed within clusters, `G/(G-1)` correction |

Notes:

- `cs` and `sa` need the cluster to be constant within unit (units
  nested in clusters). A time-varying cluster raises `ValueError`.
- `bjs` uses the leave-own-cluster-out cohort x period average for the
  treated-cell residuals by default (BJS Appendix A.6). Pass
  `leave_out=False` for the plain group mean.
- An unknown column name raises `ValueError` for every engine.
- `twfe` defaults to unclustered robust SEs. With serially correlated
  errors, pass at least `cluster="unit_id"`.
- Synthetic DiD (`engines.sdid`) SEs are unit-level by construction
  (jackknife / placebo over units); it raises on any other `cluster=`.
  Kaplan-Meier ignores `cluster=` with a warning.

## Before 1.1.0

Up to and including 1.0.3, `cs`, `sa` and `bjs` accepted `cluster=` and
ignored it, and `twfe` clustered by unit whatever column was named. In
addition, `bjs` reported `std(gaps) / sqrt(n_treated_cells)`, which
treats treated cells as independent and ignores imputation error, and
`sa` combined event-time SEs as if the event-time estimates were
independent. Results produced with those versions and `cluster=` set
should be re-run.

## Validation

A Monte Carlo with a known truth checks coverage of the nominal 95%
interval. The panel has 4 units per cluster and 16 periods. Treatment
is assigned by cluster in three staggered cohorts plus a never-treated
group. Errors are a cluster x period shock plus AR(1) unit noise, and
effects vary by cohort and event time (constant for TWFE, so that TWFE
is unbiased). Each row is 1,000 draws, clustering on the cluster column
unless stated.

| Estimator / SE | coverage, 30 clusters | coverage, 80 clusters |
|---|---|---|
| `bjs` 1.0.3 SE | 0.41 | 0.43 |
| `bjs` 1.1.0, clustered | 0.93 | 0.96 |
| `bjs` 1.1.0, unit-level (wrong level for this design) | 0.82 | 0.85 |
| `cs` unit-level (what 1.0.3 returned with `cluster=`) | 0.78 | 0.80 |
| `cs` 1.1.0, clustered | 0.94 | 0.95 |
| `sa` 1.0.3 SE | 0.56 | 0.69 |
| `sa` 1.1.0, clustered | 0.92 | 0.94 |
| `twfe` robust | 0.74 | 0.77 |
| `twfe` clustered by unit (what 1.0.3 returned with `cluster=`) | 0.85 | 0.87 |
| `twfe` 1.1.0, clustered | 0.95 | 0.96 |

The old `bjs` and `sa` SEs were too small even without clustering.
With independent errors (no cluster shock, no autocorrelation) and the
default unit-level SEs, coverage was 0.68 for `bjs` 1.0.3 and 0.73 for
`sa` 1.0.3; in 1.1.0 it is 0.95 and 0.93.

With 30 clusters coverage is a little under 95%, which is the usual
few-clusters shortfall of normal critical values. With fewer clusters
than that, treat the intervals as optimistic. `scripts/did_se_coverage.py` reproduces the 1.1.0 rows. The suite keeps a
200-draw version of the BJS check
(`factor_factory/tests/test_engines/test_did_clustering.py`), plus
exact cross-checks: TWFE against statsmodels' dummy-variable OLS
cluster SE, the BJS variance against a dense-matrix implementation of
Theorem 3, and `cs` / `sa` with singleton clusters against the upstream
unit-level SE.

## References

- Borusyak, K., Jaravel, X., & Spiess, J. (2024). Revisiting event-study designs: Robust and efficient estimation. *Review of Economic Studies*, 91(6), 3253–3285. https://doi.org/10.1093/restud/rdae007
- Callaway, B., & Sant'Anna, P. H. C. (2021). Difference-in-differences with multiple time periods. *Journal of Econometrics*, 225(2), 200–230.
- Sun, L., & Abraham, S. (2021). Estimating dynamic treatment effects in event studies with heterogeneous treatment effects. *Journal of Econometrics*, 225(2), 175–199.
- Cameron, A. C., & Miller, D. L. (2015). A practitioner's guide to cluster-robust inference. *Journal of Human Resources*, 50(2), 317–372.
