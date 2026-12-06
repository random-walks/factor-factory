# factor-factory

[![PyPI version](https://img.shields.io/pypi/v/factor-factory.svg)](https://pypi.org/project/factor-factory/)
[![Python versions](https://img.shields.io/pypi/pyversions/factor-factory.svg)](https://pypi.org/project/factor-factory/)
[![CI](https://github.com/random-walks/factor-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/random-walks/factor-factory/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![mypy: strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy.readthedocs.io/en/stable/config_file.html#confval-strict)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)

A domain-agnostic factor-model and analysis-pipeline framework. Engines plug in through a shared Protocol, results render through [jellycell](https://github.com/random-walks/jellycell), and it includes Python implementations of **Synthetic Difference-in-Differences** (Arkhangelsky et al. 2021, AER) and the **four-way mediation decomposition** (VanderWeele 2014, Epidemiology), ported from the R packages synthdid and CMAverse.

Authored by [Blaise Albis-Burdige](https://blaiseoss.com/).

One `Panel` shape serves every domain. The synthetic conformance fixtures cover civic, finance, health, agriculture and more (see [supported domains](https://github.com/random-walks/factor-factory/blob/main/docs/supported-domains.md)). Add a domain by writing extractors; add a method by writing an engine adapter (typically ~150 lines) that fits the Protocol.

---

## Install

```bash
# Default install: tidy layer + diagnostics + jellycell (no engines)
uv add factor-factory            # or: pip install factor-factory

# With specific engine families
uv add "factor-factory[did,survival,event-study]"

# Every engine family
uv add "factor-factory[all]"
```

Supports **Python 3.12+**. `pip install` works the same way.

## Quick start

Scaffold a showcase, run it, render tearsheets:

```bash
python -m factor_factory scaffold my-showcase
cd my-showcase
python notebooks/01_load.py
```

The scaffolded notebook builds a synthetic panel, runs a TWFE DiD via `factor_factory.engines.did.estimate`, saves a parallel-trends figure, and regenerates all five canonical manuscripts (`METHODOLOGY.md`, `DIAGNOSTICS_CHECKLIST.md`, `FINDINGS.md`, `MANUSCRIPT.md`, `AUDIT.md`).

The canonical pattern inside a notebook:

```python
from datetime import date
from factor_factory.tidy import Panel, TreatmentEvent
from factor_factory.engines.did import estimate as did_estimate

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

# Multi-engine DiD in one call — TWFE + Callaway-Sant'Anna side-by-side
results = did_estimate(panel, methods=("twfe", "cs"), cluster="unit_id")
print(results.summary_table())
```

See the [getting-started guide](https://github.com/random-walks/factor-factory/blob/main/docs/getting-started.md) for cross-domain examples (finance event study, multi-arm RCT, agronomic dose-response, chemistry IC₅₀ assay, etc.).

---

## Architecture

```
raw records
  ↓ tidying              factor_factory.tidy         Panel + TreatmentEvent + Provenance + RecordView
tidied panel
  ↓ diagnostics          factor_factory.diagnostics  SMD, parallel-trends, residuals, balance
diagnostic-annotated panel
  ↓ modeling             factor_factory.engines      18 engine families (see below)
modeling results
  ↓ reporting            factor_factory.jellycell    5 tearsheet renderers + scaffold CLI
                         factor_factory.reporting    Quarto (.qmd) alternative
```

Every engine family follows the same shape: a frozen `Result` dataclass + an `Engine` Protocol + a registry-backed `estimate()` dispatcher. Adapters wrap external packages (`linearmodels`, `differences`, `lifelines`, `rdrobust`, `pysyncon`, `econml`, `DoubleML`, `ruptures`, `sktime`, `pyfixest`, `esda`, `tick`, `ndlib`, …) or roll their own math when no canonical package exists.

See the [design contracts](https://github.com/random-walks/factor-factory/blob/main/docs/design-contracts.md) for the data contract and the [reference architecture](https://github.com/random-walks/factor-factory/blob/main/docs/reference/architecture.md) page for the full engine-family contract.

---

## Shipping engine families

Install the extras you need; unlisted adapters fail-fast with a crisp `ImportError` pointing at the right `pip install factor-factory[<family>]`.

| Family | Adapters | Extra | Canonical citation |
|---|---|---|---|
| **DiD** | `twfe`, `cs` (Callaway-Sant'Anna), `sa` (Sun-Abraham), `bjs` (Borusyak-Jaravel-Spiess); `cluster=` on all four ([SE notes](https://github.com/random-walks/factor-factory/blob/main/docs/cookbook/did-standard-errors.md)) | `[did]` | Goodman-Bacon 2021 / Callaway-Sant'Anna 2021 / Sun-Abraham 2021 / Borusyak et al. 2024 |
| **Survival** | `kaplan_meier`, `cox_ph` (+ `strata=`) | `[survival]` | Kaplan-Meier 1958 / Cox 1972 |
| **Event Study** | `market_adjusted`, `fama_french` (FF3/FF5/Carhart-4) | `[event-study]` | MacKinlay 1997 / Fama-French 1993 & 2015 |
| **Synthetic DiD** | `sdid` — jackknife + placebo inference | (built-in) | **[Arkhangelsky et al. 2021 (AER)](https://doi.org/10.1257/aer.20190159)** |
| **Mediation** | `four_way` — CDE / INTref / INTmed / PIE + `sensitivity()` | (built-in) | **[VanderWeele 2014 (Epidemiology)](https://doi.org/10.1097/EDE.0000000000000121)** |
| **RDD** | `rd_robust` (sharp + fuzzy) | `[rdd]` | Calonico-Cattaneo-Titiunik 2014 |
| **SCM** | `pysyncon`, `augmented`, `matrix_completion` | `[scm]` | Abadie et al. 2010 / Ben-Michael et al. 2021 / Athey et al. 2021 |
| **Heterogeneous TE** | `causal_forest`, `bcf` | `[het-te]` | Wager-Athey 2018 / Hahn-Murray-Carvalho 2020 |
| **DoubleML** | `plr` | `[dml]` | Chernozhukov et al. 2018 |
| **Changepoint** | `ruptures` (Pelt / BinSeg / Window) | `[changepoint]` | Truong-Oudre-Vayatis 2020 |
| **STL** | `sktime_stl` | `[stl]` | Cleveland et al. 1990 |
| **Panel regression** | `pyfixest` (HDFE) | `[panel-reg]` | Correia 2016 |
| **Spatial** | `morans_i` | `[spatial]` | Moran 1950 / Anselin 1995 |
| **Inequality** | `theil_t` (+ between/within decomposition) | (built-in) | Theil 1967 |
| **Reporting bias** | `latent_em` (two-class EM) | (built-in) | Dempster-Laird-Rubin 1977 |
| **Hawkes** | `tick` | `[hawkes]` | Hawkes 1971 / Bacry et al. 2013 |
| **Climate** | `mann_kendall` (+ Sen's slope) | (built-in) | Mann 1945 / Kendall 1948 |
| **Diffusion** | `ndlib_sir` | `[diffusion]` | — |

**18 engine families, 30+ adapters.** Inspect `factor_factory.engines.<family>.registry` for what is installed in your environment.

---

## SDID and four-way mediation

Both methods have canonical R packages and, when these engines were written, no maintained Python equivalent. Each engine's docstring links the paper and the reference R package.

### `engines.sdid` — Synthetic Difference-in-Differences

> Arkhangelsky, D., Athey, S., Hirshberg, D. A., Imbens, G. W., & Wager, S. (2021). Synthetic Difference-in-Differences. *American Economic Review*, 111(12), 4088–4118. [doi:10.1257/aer.20190159](https://doi.org/10.1257/aer.20190159)
>
> Reference R implementation: [synthdid](https://synth-inference.github.io/synthdid/)

SDID combines unit weights (synthetic-control style) with time weights and a weighted DiD estimator, which makes it less dependent on parallel trends than plain DiD when units have heterogeneous trends. The R `synthdid` package is canonical; partial Python ports like `pysdid` are lightly maintained.

Our adapter:

- Solves the unit- and time-weights QPs via `scipy.optimize.minimize` (SLSQP), no `cvxpy` dependency
- Uses the regularization `ζ = (N_tr · T_post)^(1/4) · σ̂` from AER §3.3
- Computes the closed-form weighted-DiD ATT for binary block treatment
- Supports **both** jackknife (AER §3.4 default) **and** placebo inference (preferred for single-treated-unit panels)
- Returns unit weights + time weights so analysts can interrogate the synthetic control

On the `sdid_block_treatment_panel` fixture (true ATT 4.0, five treated units with heterogeneous trends) it returns ATT 4.535 with jackknife SE 0.245, about two SEs above the truth on that draw. The jackknife currently drops only treated units (R `synthdid` drops every unit), so treat its SE as a lower bound.

### `engines.mediation.FourWayMediationEngine` — VanderWeele's four-way decomposition

> VanderWeele, T. J. (2014). A unification of mediation and interaction: A four-way decomposition. *Epidemiology*, 25(5), 749–761. [doi:10.1097/EDE.0000000000000121](https://doi.org/10.1097/EDE.0000000000000121)
>
> Reference R implementation: [CMAverse](https://bs1125.github.io/CMAverse/)

Decomposes a treatment's total effect into:

- **CDE** (Controlled Direct Effect)
- **INTref** (Reference Interaction)
- **INTmed** (Mediated Interaction)
- **PIE** (Pure Indirect Effect)

`statsmodels.stats.mediation` only provides the simpler Imai-Keele-Tingley two-component decomposition (NDE / NIE). The `mediation` package on PyPI is stale. Our adapter ports the linear-linear case from the Epidemiology paper directly with bootstrap inference (1000 resamples by default), and adds an unobserved-confounding sensitivity analysis (`.sensitivity(rho_range, n_points)`) ported from CMAverse's rho-test.

Validates against a fixture with known components — recovers all four within 1 SE:

| Component | True | Estimated | SE |
|---|---|---|---|
| CDE | 2.00 | 2.004 | 0.087 |
| PIE | 1.50 | 1.514 | 0.070 |
| INTmed | 0.45 | 0.397 | 0.085 |
| INTref | 0.15 | 0.137 | 0.030 |

---

## Domain coverage

Cross-domain conformance fixtures exercise the Panel contract across data shapes from NYC-civic to chemistry. These are synthetic panels, not real-world deployments. See the [supported-domains page](https://github.com/random-walks/factor-factory/blob/main/docs/supported-domains.md) for the full matrix.

| Domain | Fixture | Engines that fit |
|---|---|---|
| NYC-civic / public policy | `staggered_did_panel` | DiD (twfe, cs, sa, bjs, sdid) |
| Finance event study | `finance_event_study_panel` | DiD twfe, Event Study (market_adjusted, fama_french) |
| Population health — longitudinal | `rct_longitudinal_panel` | DiD per-arm |
| Population health — survival | `survival_oncology_panel` | Survival (kaplan_meier, cox_ph, stratified) |
| Population health — mediation | `mediation_panel` | Mediation four_way |
| Agriculture / dose-response | `agronomic_dose_response_panel` | DiD twfe (continuous treatment) |
| Chemistry / pharmacology | `chem_assay_panel` | Analyst-fit dose-response |
| Climate anomaly | `climate_anomaly_panel` | DiD, Climate (mann_kendall) |
| Education / value-added | `education_value_added_panel` | DiD, Mediation |
| Energy / utilities | `energy_consumption_panel` | DiD, STL |
| Marketing / A-B testing | `marketing_uplift_panel` | Per-arm TWFE, Mediation, Het-TE (causal_forest) |
| Macroeconomics | `macroeconomic_country_panel` | DiD, SDID, Panel regression (HDFE) |
| Ecology / conservation | `ecology_biodiversity_panel` | DiD, Spatial (morans_i) |
| Network / social diffusion | `network_diffusion_panel` | Diffusion (ndlib_sir) |
| Multi-state policy block | `sdid_block_treatment_panel` | DiD twfe, SDID (the headline use-case) |
| Test-score cutoff | `rdd_sharp_cutoff_panel` | RDD rd_robust |
| Single treated state | `scm_single_treated_state_panel` | SCM (augmented, matrix_completion) |

GWAS / biobank-scale genetics is **deliberately out of scope** — scale, file formats, and inference shape all mismatch. Use [hail](https://hail.is/), [pysnptools](https://fastlmm.github.io/PySnpTools/), [PLINK 2.0](https://www.cog-genomics.org/plink/2.0/), or [BOLT-LMM](https://alkesgroup.broadinstitute.org/BOLT-LMM/) instead. Full rationale on the supported-domains page.

---

## Documentation

The docs are Markdown in [`docs/`](https://github.com/random-walks/factor-factory/tree/main/docs) (a Sphinx config is included: `make docs` builds them locally). There is no hosted docs site yet.

| Page | Purpose |
|---|---|
| [Getting started](https://github.com/random-walks/factor-factory/blob/main/docs/getting-started.md) | Install, scaffold, build a Panel, run estimators, render manuscripts |
| [Cookbook](https://github.com/random-walks/factor-factory/tree/main/docs/cookbook/) | Per-adapter worked examples (DiD, Survival, Event Study, SDID, Mediation, RDD, SCM) |
| [Supported domains](https://github.com/random-walks/factor-factory/blob/main/docs/supported-domains.md) | Domain matrix + extension patterns + GWAS-exclusion rationale |
| [Design contracts](https://github.com/random-walks/factor-factory/blob/main/docs/design-contracts.md) | The canonical Panel data-shape contract |
| [Jellycell integration](https://github.com/random-walks/factor-factory/blob/main/docs/jellycell-integration.md) | Cell conventions + tearsheet renderers |
| [Reference / architecture](https://github.com/random-walks/factor-factory/blob/main/docs/reference/architecture.md) | 6-layer pipeline + dependency order |
| [Reference / contracts](https://github.com/random-walks/factor-factory/blob/main/docs/reference/contracts.md) | Locked Panel / Engine Protocol / Tearsheet JSON snapshots |
| [Reference / piggyback-map](https://github.com/random-walks/factor-factory/blob/main/docs/reference/piggyback-map.md) | Which upstream packages each adapter wraps |
| [Migration v0 → v1](https://github.com/random-walks/factor-factory/blob/main/docs/migration/v0-to-v1.md) | Upgrade guide for downstream adopters |
| [Contributing](https://github.com/random-walks/factor-factory/blob/main/CONTRIBUTING.md) | Dev setup + contract ceremony + PR checklist |

---

## Contributing

PRs welcome — especially new engine families. Factor-factory is an **adapter-first** framework: before writing engine math from scratch, consult the [piggyback map](https://github.com/random-walks/factor-factory/blob/main/docs/reference/piggyback-map.md). See [CONTRIBUTING.md](https://github.com/random-walks/factor-factory/blob/main/CONTRIBUTING.md) for the full workflow, and [AGENTS.md](https://github.com/random-walks/factor-factory/blob/main/AGENTS.md) / [CLAUDE.md](https://github.com/random-walks/factor-factory/blob/main/CLAUDE.md) for coding-agent conventions and slash-commands.

## Citing

If you use factor-factory in academic work, please cite:

- **The engine-specific canonical paper(s)** — each adapter's docstring carries the DOI + reference R-package URL.
- **This software record** — via [CITATION.cff](https://github.com/random-walks/factor-factory/blob/main/CITATION.cff) (Zenodo-compatible).

## License

MIT. See [LICENSE](https://github.com/random-walks/factor-factory/blob/main/LICENSE). The sibling packages [nyc311](https://github.com/random-walks/nyc311) and [nyc-geo-toolkit](https://github.com/random-walks/nyc-geo-toolkit) are also MIT; [jellycell](https://github.com/random-walks/jellycell) is Apache-2.0.
