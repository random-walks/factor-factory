# factor-factory

A domain-agnostic factor-model and analysis-pipeline framework. Engines plug in through a shared Protocol, results render through jellycell, and it includes Python implementations of two methods whose canonical versions are R packages:

- **Synthetic Difference-in-Differences** (Arkhangelsky et al. 2021; R `synthdid`)
- **Four-way mediation decomposition** (VanderWeele 2014; R `CMAverse`)

One `Panel` shape serves every domain; the synthetic conformance fixtures cover civic, finance, health, agriculture and more (see [supported domains](supported-domains.md)). Add a domain by writing extractors; add a method by writing an engine adapter (typically ~150 lines) that fits the Protocol.

## Install

```bash
uv add "factor-factory[did,survival,event-study]"   # or: pip install ...
# or every engine family:
uv add "factor-factory[all]"
```

## Scaffold a showcase

```bash
python -m factor_factory scaffold my-showcase
cd my-showcase
python notebooks/01_load.py
```

## Where to next

```{toctree}
:maxdepth: 2
:caption: User guide

getting-started
supported-domains
design-contracts
jellycell-integration
```

```{toctree}
:maxdepth: 2
:caption: Cookbook

cookbook/did-twfe
cookbook/did-callaway-santanna
cookbook/did-standard-errors
cookbook/survival-km
cookbook/survival-cox
cookbook/event-study-market-adjusted
cookbook/sdid
cookbook/mediation-four-way
cookbook/rdd
cookbook/scm
```

```{toctree}
:maxdepth: 2
:caption: Migration

migration/v0-to-v1
```

```{toctree}
:maxdepth: 2
:caption: Reference

reference/architecture
reference/contracts
reference/piggyback-map
apidocs/index
```

```{toctree}
:maxdepth: 2
:caption: Development

development/contributing
development/adding-an-engine
development/releasing
development/dev-setup
development/testing
```

## Status

factor-factory is at 1.x on PyPI with 18 engine families (DiD, survival, event study, synthetic DiD, mediation, RDD, SCM, heterogeneous treatment effects, DoubleML, changepoint, STL, panel regression, spatial, inequality, reporting bias, Hawkes, climate and diffusion), the jellycell tearsheet renderers, and synthetic conformance fixtures across domains. CI runs pytest on Python 3.12 and 3.13 (Linux, macOS, Windows), ruff, mypy strict and a strict Sphinx build. These docs are not hosted yet; read them on GitHub or build them with `make docs`. The batch plan that got here is in [`docs/og_context/06_post_v0.1_roadmap.md`](https://github.com/random-walks/factor-factory/blob/main/docs/og_context/06_post_v0.1_roadmap.md).
