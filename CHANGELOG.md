# Changelog

All notable changes are documented here per [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

**Versioning policy:** patch bumps are cheap. Lean toward frequent small
releases. See [`docs/development/releasing.md`](docs/development/releasing.md)
and [`.claude/skills/release-bump.md`](.claude/skills/release-bump.md) for
the patch / minor / major rubric. Contract invariants (Panel / Engine
Protocol / Tearsheet JSON) are documented in
[`docs/reference/contracts.md`](docs/reference/contracts.md); breaking any
of them requires a major bump post-1.0.

## [Unreleased]

## [1.1.1] — 2026-12-06

Docs and package metadata only; no code changes.

### Fixed

- README and `docs/index.md` linked a Read the Docs site that does not
  exist. The badge is gone, links point at the Markdown docs on GitHub
  (absolute URLs, so they work on PyPI too), and the README says there
  is no hosted docs site. `CITATION.cff` `url` follows.
- README said jellycell has "the same license"; jellycell is
  Apache-2.0 (factor-factory, nyc311 and nyc-geo-toolkit are MIT).
- Engine-family count is 18, not 17. The DiD row lists the registry
  keys (`cs`, `sa`, `bjs`) users actually pass.
- The SDID "validated" line now reports the fixture result as it is
  (4.535 vs a true 4.0, about two SEs high) and notes that the
  jackknife drops only treated units.
- Security / conduct contact address updated to
  `albisburdige@protonmail.com` (`SECURITY.md`, `CODE_OF_CONDUCT.md`,
  issue-template config).

### Changed

- Removed "the only production-grade Python implementations" and the
  "Python-ecosystem gap closed" tags; the package is classified Alpha.
- Author link and PyPI Homepage point at blaiseoss.com; `[project.urls]`
  gains Documentation and Changelog.
- Install snippets lead with `uv add`; the Claude Code slash-command
  list moved out of the README (it lives in AGENTS.md / CLAUDE.md).

## [1.1.0] — 2026-12-06

Fixes DiD standard errors: `cluster=` was silently ignored by `cs`,
`sa` and `bjs`, and misapplied by `twfe` (see Fixed). Also carries an
alignment pass against upstream jellycell v1.4.0. Jellycell
1.3.2–1.3.5 closed every one of the original `#10–#15` upstream
issues our `factor_factory.jellycell` shims were built around; 1.4.0 added a generic `jellycell.tearsheets`
in-notebook API orthogonal to our five-template showcase renderers.
Pin floor raised from `>=1.3.5` to `>=1.4.0` so scaffolded projects
can rely on the new upstream API being available.

### Added

- **`/release` slash-command** (`.claude/commands/release.md`) — full
  end-to-end release flow with a comprehensive preflight (clean tree,
  up-to-date with `origin/main`, non-empty `[Unreleased]`, ruff + mypy,
  pytest, strict Sphinx build, `hatch build`, no tag collision), then
  rolls the version, commits, creates an annotated tag, and opens a
  release PR against `main` by default. `--direct` flag pushes `main`
  + tag instead for environments where that's policy. Preflight always
  runs before any file is modified; if anything fails, the tree is
  untouched. CLAUDE.md updated with the command listing.
- **Ad-hoc tearsheet cell in scaffold template**
  (`factor_factory/jellycell/notebooks/_templates/01_load.py`). New
  `name=adhoc_tearsheets` cell demonstrates upstream
  `jellycell.tearsheets.*` (1.4.0+) as a complement to factor_factory's
  five fixed-schema renderers. Writes `manuscripts/_adhoc/findings_inline.md`
  + `methodology_inline.md` so output doesn't collide with the
  canonical five. Rule of thumb:
  - `factor_factory.jellycell.tearsheets.*` → the five canonical
    showcase manuscripts (disk-driven, Jinja2, `<!-- tearsheet:freeze -->`
    splice).
  - `jellycell.tearsheets.*` → ad-hoc per-subgroup / per-sensitivity
    tearsheets from an in-memory dict.
- Regression test
  (`test_scaffold_template_surfaces_both_tearsheet_patterns`)
  asserting the scaffold template keeps both cells in sync.

### Changed

- **Pin floor raised**: default dep constraint
  `jellycell[server]>=1.3.5,<2` → `>=1.4.0,<2`. Benign for users on
  any modern jellycell (1.3.5→1.4.0 is additive upstream); users
  pinned below 1.4.0 must upgrade. `uv.lock` regenerated; installed
  jellycell bumped 1.3.5 → 1.4.0. CLAUDE.md, `docs/migration/v0-to-v1.md`,
  and `docs/og_context/06_post_v0.1_roadmap.md` §0.4 updated.
- **Docstrings** in `factor_factory/jellycell/{figure,cells,__init__}.py`
  no longer describe upstream jellycell as broken. All six original
  `random-walks/jellycell` issues are closed; the shims are retained
  as stable public API that insulates downstream consumers from
  jellycell minor-version churn. No behavior changes.

### Fixed

- **`cluster=` was silently ignored by three of the four DiD engines.**
  In 1.0.3 and earlier, `engines.did` engines `cs` (Callaway-Sant'Anna),
  `sa` (Sun-Abraham) and `bjs` (Borusyak-Jaravel-Spiess) accepted
  `cluster=` and ignored it, and `twfe` clustered by unit whatever
  column was named. Two engines also had SEs that were wrong even at
  the unit level: `bjs` reported `std(gaps)/sqrt(n_treated_cells)`,
  which treats treated cells as independent and ignores imputation
  error, and `sa` combined event-time SEs as if the event-time
  estimates were independent. Point estimates are unchanged. SEs, CIs
  and p-values change, usually upwards. **Re-run any analysis that set
  `cluster=` with `cs`, `sa` or `bjs`, used `bjs` or `sa` SEs at all, or
  passed a non-unit column to `twfe`.** Now:
  - `twfe`: `cluster="unit_id"` / `"period"` / any column clusters on
    that level via `linearmodels`. `cluster=None` is unchanged
    (heteroskedasticity-robust).
  - `bjs`: the BJS (2024) Theorem 3 conservative cluster-robust
    variance, with leave-own-cluster-out cohort x period averages
    (Appendix A.6; `leave_out=False` turns that off). `cluster=None`
    clusters by unit, as Stata's `did_imputation` does. The FE step is
    solved from count-based normal equations, so no dummy matrix is
    built.
  - `cs`: `None` / `"unit_id"` keeps the upstream `differences`
    unit-level influence-function SE. Any other column sums the
    aggregated influence function within clusters (`G/(G-1)`
    correction); units must nest in clusters. `differences`' own
    `cluster_var` path fails on current pandas/numpy, so it is not used.
  - `sa`: the ATT is still the equal-weight average of post-treatment
    event-time effects, now with its SE from the joint influence
    function (`differences` `overall=True` event aggregation),
    clustered as for `cs`.
  - An unknown `cluster=` column raises `ValueError` for every DiD
    engine.
  - Validation, 1,000-draw Monte Carlo with cluster-correlated errors
    and 30 clusters, coverage of the nominal 95% CI (old → new):
    `bjs` 0.41 → 0.93, `cs` 0.78 → 0.94, `sa` 0.56 → 0.92,
    `twfe` 0.85 → 0.95. With 80 clusters all four reach 0.94-0.96. With
    independent errors and default (unit-level) SEs, `bjs` goes from
    0.68 to 0.95 and `sa` from 0.73 to 0.93. Full tables in
    `docs/cookbook/did-standard-errors.md`.
- **Engines that cannot cluster now say so.** `engines.sdid`
  (jackknife / placebo SEs are unit-level by construction) raises
  `ValueError` on any `cluster=` other than `None` / `"unit_id"`.
  `engines.survival` `kaplan_meier` warns that it ignores `cluster=`.
  `cox_ph`, `panel_reg` (pyfixest) and `rdd` (rdrobust) already
  passed `cluster=` through and are unchanged.
- **Scaffold template `deps=` tag bug**
  (`factor_factory/jellycell/notebooks/_templates/01_load.py`). The
  tearsheets cell emitted `tags=["jc.step", "deps=did,trends"]`,
  which nbformat rejects at validation time (`^[^,]+$` per tag), so
  every scaffolded showcase tripped `NotebookValidationError` on
  first `jellycell run`. Fixed by splitting into one `deps=` tag
  per upstream dep: `"deps=did", "deps=trends"`. Regression test
  (`test_scaffold_template_tags_have_no_commas`) parametrized over
  every percent-format notebook template in `_templates/`. This
  matches upstream jellycell 1.4.0's new auto-fixable
  `deps-no-comma` lint rule.
- Same wrong-form example in
  `docs/og_context/03_specs/jellycell_integration.md` §Conventions.
- **pandas 3 compatibility.** A fresh `pip install` now resolves
  pandas 3.x, which the `pandas>=2.2` floor allows. Two problems
  showed up with it. `engines.did.twfe` no longer type-checks under
  pandas-stubs 3.x, because `float()` was called on a `Series.iloc`
  scalar; it now goes through `.to_numpy()`, with no change in
  behaviour. The batch-11 test helpers no longer call
  `DataFrame.sort_index(inplace=True)`, which pandas 3.1 deprecates
  through `Pandas4Warning`, and the test suite treats warnings as
  errors. The test suite and mypy pass on both pandas 2.3.x (the
  lock) and 3.1.x. pandas is not capped.

### Docs

- New `docs/cookbook/did-standard-errors.md`: what each DiD engine's
  SE is for each `cluster=` value, and the Monte Carlo coverage table.
  `did-twfe.md` and `did-callaway-santanna.md` corrected: they used a
  non-existent `method=` argument and `event_time_agg=` option, and
  the CS page claimed `differences` picked up a cluster column on its
  own.
- `engines.did.estimate` docstring documents `cluster=` per engine and
  drops a stale "v0.2+" reference.
- `docs/jellycell-integration.md` rewritten to:
  - Lead with the ergonomic value (per-cell import helper,
    path-only figure convenience, five-template scaffolder) rather
    than the historical bug-workaround framing.
  - Add a "Coordinated upstream items (historical)" table enumerating
    each closed issue and the jellycell release that shipped it.
  - Add "When to use upstream `jellycell.tearsheets` instead" —
    routing rule for the five fixed-schema showcase renderers vs
    upstream's generic in-notebook API, with a concrete two-cell
    code example matching what scaffolded notebooks now emit.
    Cross-refs the nyc-geo-toolkit `boundary-explorer-tearsheet`
    showcase as the canonical in-memory pattern. Clarifies
    `jt.audit()` (per-notebook cell-by-cell) vs our `audit.py`
    (project-state AUDIT.md) so readers don't conflate the two
    "audit" names.
  - Correct the cell-deps example with the multi-`deps=` form and
    an explicit warning about nbformat's no-comma rule.
  - Drop `#J1 / #J2 / #J4` jargon (no longer meaningful now that the
    issues are closed).
- `docs/og_context/02_implementation_plan.md` — jellycell
  coordination note marked historical.
- `docs/og_context/03_specs/jellycell_integration.md` — the two
  long-standing "Open questions" about deprecating shims + template
  customization are now resolved in-line.

### Contracts

No contract touches. Panel / Engine Protocol / Tearsheet JSON
snapshot version unchanged.

## [1.0.3] — 2026-04-21

Patch: unblock the `het_te` test suite on current upstreams (econml
0.16 / scipy 1.17) and bring the repo's author metadata + standard OSS
infra up to parity with the sibling NYC packages.

### Added

- **Authoritative authorship across package metadata** to match the sibling
  `random-walks` NYC libraries: `Authored by [Blaise Albis-Burdige](https://blaiseab.com/).`
  line in the README, `authors = [{ name = "Blaise Albis-Burdige" }]` in
  `pyproject.toml`, and matching author arrays in `CITATION.cff`.
- **Standard open-source infra files** mirrored from the sibling NYC repos:
  `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1), `SECURITY.md` (private
  vulnerability reporting via `blaise@buenaola.io`), `.github/CODEOWNERS`,
  `.github/dependabot.yml` (weekly Actions updates), `.github/release.yml`
  (GitHub release-notes filter that excludes bot authors), and
  `.github/ISSUE_TEMPLATE/{bug_report.yml,feature_request.yml,config.yml}`.

### Fixed

- **`test_causal_forest_if_econml`**: econml 0.16+ enforces
  `n_estimators % subforest_size == 0` (default `subforest_size=4`).
  The test fixture passed `n_estimators=50` which tripped the new
  invariant — bumped to 48 (closer to 50 than 52, same statistical
  power for ATE recovery).
- **`test_bcf_recovers_ate_on_synthetic`**: scipy 1.17 deprecated the
  `disp`/`iprint` options on the L-BFGS-B solver, and sklearn's
  `LogisticRegression` still passes them. Added a targeted
  `filterwarnings` entry for the L-BFGS-B message so the DeprecationWarning
  stops being elevated to a test error. Drop the filter once sklearn
  migrates.

## [1.0.2] — 2026-04-19

Small post-v1.0.0 housekeeping pass before downstream showcase adoption.

**Note on v1.0.1:** the v1.0.1 tag was cut in the same development
window but its release workflow failed at the `Set up job` step
because `astral-sh/setup-uv@v8` was used — upstream hasn't published
a `v8` moving tag (latest moving tag is `v7.6`; only `v8.1.0` exact
is available). No artifacts were published to PyPI or attached to a
GitHub Release under v1.0.1. Rather than rewrite history, v1.0.1 is
abandoned and this patch bumps to v1.0.2 with the exact-version pin.

### Changed

- **GitHub Actions pins bumped** (`.github/workflows/*.yml`) to their
  latest majors to eliminate the Node.js 20 deprecation warnings
  GitHub surfaced on the v1.0.0 release run:
  - `actions/checkout` v4 → v6
  - `actions/upload-artifact` v4 → v7
  - `actions/download-artifact` v4 → v8
  - `astral-sh/setup-uv` v3 → v8.1.0 (upstream has not published a
    `v8` moving tag yet — pinned to exact version)
  - `softprops/action-gh-release` v2 → v3
  - `pypa/gh-action-pypi-publish@release/v1` stays (moving tag by
    design per the upstream maintainer's convention).

### Fixed

- `.gitignore` adds `.claude/scheduled_tasks.lock` (MCP
  scheduled-tasks runtime-state file that was appearing as untracked
  on every developer clone with the plugin enabled).

## [1.0.1] — 2026-04-19 — withdrawn (workflow pin typo)

Tag exists on GitHub but no artifacts published. See v1.0.2 notes.

## [1.0.0] — 2026-04-19 — v1.0 roadmap sweep (batches 0–16)

16 batches of additive work landed in one merge via PR #2. No
contract breaks; every change is backwards-compatible with v0.1.0.
First stable release; first PyPI publication.

### Added

**Claude Code infrastructure (batch 0)**

- `.claude/` — agents (`engine-reviewer`, `contract-auditor`), commands
  (`/bump`, `/engine-status`, `/contract-check`, `/add-engine`,
  `/release-check`), skills (`engine-protocol`, `piggyback-first`,
  `fixture-parity`, `release-bump`, `tearsheet-json-contract`),
  `launch.json`, `settings.local.json`.
- `CONTRIBUTING.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `Makefile`,
  `scripts/preview_tearsheet.sh`, `scripts/extract_release_notes.py`.
- `CLAUDE.md` promoted from stub to dense one-pager.
- `docs/og_context/06_post_v0.1_roadmap.md` — the 16-batch plan.

**Sphinx + Read the Docs (batch 1)**

- `docs/conf.py` (furo + myst-parser + autodoc2 + sphinx-design +
  sphinx-copybutton + sphinx-llms-txt), `.readthedocs.yaml`,
  `docs/index.md`, `docs/reference/architecture.md`, contracts snapshot,
  piggyback-map, 5 development pages, 8 cookbook pages (7 stubs + RDD +
  SCM), `docs/references.bib` with 17 canonical citations.
- CI `docs` job runs `sphinx-build -W --keep-going` + HTML artifact.
- `docs` extras group in pyproject.toml.

**Release automation + uv.lock (batch 2)**

- `.github/workflows/release.yml` — OIDC trusted publisher, build →
  publish → github-release chain.
- `scripts/extract_release_notes.py`, `CITATION.cff`, `uv.lock` (232 packages).

**Cross-platform CI (batch 3)**

- `.github/workflows/ci.yml` test matrix expanded to
  `{ubuntu, macos, windows}` × `{py3.12, py3.13}`.

**Framework polish (batch 4)**

- Public `Panel.attach_treatment_columns(events, replace=False)`.
- `Panel.validate(strict=True)` kwarg — `strict=False` skips O(n) checks.
- `Panel.__init__(..., validate=True)` kwarg.
- `Panel.summary()` — dict with n_units, n_periods, n_records, freq,
  period_kind, dimension, outcome_cols, n_treatment_events,
  treated_unit_share, weights_col, has_record_view, provenance.
- `<Family>Result.summary_table()` — added on DidResult, SurvivalResult,
  EventStudyResult, SdidResult, MediationResult for engine-family parity.
- `from_records` raises crisp error when all `record_view_columns` are
  missing from records.

**SDID + Mediation completeness (batch 5)**

- `engines.sdid.estimate(inference="placebo", n_placebo=200)` option —
  placebo-test inference alternative to jackknife.
- `MediationResult.sensitivity(rho_range, n_points)` — unobserved-
  confounding sensitivity analysis (CMAverse rho-test port).
- `MediationResult.outcome_family` / `mediator_family` fields
  (default `"linear"`; `"logistic"` reserved for future MC-integration
  extension).

**DiD + survival + event-study extensions (batch 6)**

- `engines.did.sun_abraham` — Sun-Abraham (2021) IW estimator via
  `differences.ATTgt` event-study aggregation.
- `engines.did.borusyak_jaravel_spiess` — BJS (2024) imputation
  estimator (homegrown, no upstream required).
- `engines.survival.cox_ph(..., strata=)` — stratified Cox PH.
- `engines.event_study.fama_french` — FF3/FF5/Carhart-4 market-model
  event study with cached factor-series loader + live
  pandas-datareader fallback.

**New engine families (batches 7–12)**

- `engines.rdd` — Regression Discontinuity via rdrobust
  (Calonico-Cattaneo-Titiunik 2014). Sharp + fuzzy designs.
- `engines.scm` — Synthetic Control: `augmented` (Ben-Michael et al. 2021)
  homegrown + `pysyncon` classic (Abadie et al. 2010).
- `engines.het_te` — Heterogeneous TEs: `causal_forest` (econml,
  Wager-Athey 2018) + `bcf` (simplified Hahn-Murray-Carvalho 2020 port).
- `engines.dml` — DoubleML: `plr` (Chernozhukov et al. 2018 partially-
  linear-regression).
- `engines.changepoint` — Changepoint detection: `ruptures`
  (Truong-Oudre-Vayatis 2020).
- `engines.stl` — Seasonal decomposition + forecasting: `sktime_stl`
  (Cleveland et al. 1990).
- `engines.panel_reg` — HDFE panel regression: `pyfixest`
  (Correia 2016 / reghdfe Python port).
- `engines.spatial` — Spatial autocorrelation: `morans_i`
  (Moran 1950 / Anselin 1995 via esda + libpysal).
- `engines.inequality` — Decomposition: `theil_t` homegrown with
  between/within decomposition (Theil 1967).
- `engines.reporting_bias` — Under-reporting estimation: `latent_em`
  homegrown two-class EM (Dempster-Laird-Rubin 1977 framework).
- `engines.hawkes` — Self-exciting point processes: `tick` via
  HawkesExpKern (Hawkes 1971, Bacry et al. 2013).
- `engines.climate` — Trend detection: `mann_kendall` homegrown with
  Sen's slope estimator (Mann 1945 / Kendall 1948).
- `engines.diffusion` — Network diffusion: `ndlib_sir` cascade
  simulations (requires networkx.Graph passthrough).

**Framework deep-cuts (batch 13)**

- `factor_factory.tidy.PanelBuilder` — streaming panel construction
  for large record streams. O(n_cells) memory, not O(n_records).
- `tidy.socrata.bulk_fetch_async` — async variant of `bulk_fetch`
  that uses `afetch` coroutine if the adapter provides it, else
  falls back to sync via `asyncio.to_thread`.

**Testing infrastructure (batch 14)**

- Hypothesis property-based tests under `factor_factory/tests/properties/`
  covering Panel validation, PanelBuilder parity, summary shuffle-
  invariance, parquet round-trip.
- pytest-benchmark harness under `factor_factory/tests/benchmarks/`.
- pytest markers: `property`, `benchmark`, `snapshot`.
- `docs/migration/v0-to-v1.md` — concrete migration guide for
  downstream adopters.
- `dev` extras gain hypothesis, pytest-benchmark, pytest-regressions.

**Research-frontier + alternative reporting (batch 15)**

- `engines.het_te.bcf` — Bayesian Causal Forest (simplified linear-
  Gaussian port, Hahn-Murray-Carvalho 2020).
- `engines.scm.matrix_completion` — Athey-Bayati-Doudchenko-Imbens-
  Khosravi 2021 soft-impute SVD imputation.
- `factor_factory.reporting.quarto` — `render_report()` generates
  `.qmd` files from Result.to_dict() outputs for users who prefer
  Quarto rendering over jellycell.

### Changed

- Default-dependency `jellycell[server]>=1.3,<2` → `>=1.3.5,<2` to
  guarantee jellycell #16 (setup-cache), #17 (figure path-only),
  #18 (--project), #19 (jc.table), #20 (tearsheet tag filtering),
  #22 (kernel-iopub diagnostics) are available.

### Contracts

- Contract snapshots frozen at `SNAPSHOT_VERSION="1.0.0"` in
  `docs/reference/contracts.md` — Panel shape + all 5 shipping Engine
  Protocols (DiD / Survival / EventStudy / SDID / Mediation) + Tearsheet
  JSON schema. Future changes that touch these schemas bump the snapshot
  version and log a `### Contracts` entry here.

## [0.1.0] — Phase 1 skeleton (in progress)

### Added

- **Tidy layer** — domain-agnostic from the start; the same `Panel`
  shape hosts NYC-civic, finance event-study, RCT longitudinal,
  agronomic dose-response, and chemistry assay data:
  - `factor_factory.tidy.Panel` with `MultiIndex(unit_id, period)`,
    pydantic `PanelMetadata` + `TreatmentEvent` + `Provenance`, full
    `validate()` invariants, parquet round-trip.
  - `unit_id` accepts any hashable (string, int, tuple).
  - `period` supports four kinds via `period_kind=`: `"timestamp"`
    (calendar), `"integer"` (days-from-event, age-in-months),
    `"float"` (dose, temperature, concentration), `"ordinal"` (any
    orderable label). Non-time panels skip `freq`.
  - Multi-outcome panels via `outcome_cols=("primary", "secondary",
    ...)`; `Panel.outcome_col` returns the primary, `outcome_cols`
    the full tuple. Outcomes can be int (counts, indicators) or float
    (returns, yields).
  - Optional weights column via `weights_col=` (e.g., `"population"`,
    `"market_cap_mm"`, `"plot_area_ha"`).
  - `Panel.from_records` builds balanced panels from dict records or
    any object exposed by custom extractor callables; passes through
    a `provenance=` kwarg for self-describing panels.
  - `factor_factory.tidy.RecordView` — required columns just `unit_id`
    + `period`; `latitude` + `longitude` are conventional but
    optional. `distance_to_point()` raises a clear error when
    lat/lon absent.
  - `factor_factory.tidy.geography` — `BoundaryCollection` /
    `BoundaryFeature` data types, registerable boundary-source
    adapters, `centroids_from_boundaries`, pairwise haversine
    `distance_matrix`. **Optional**: panels without geography
    (finance, chemistry, RCT) skip this layer entirely.
  - `factor_factory.tidy.socrata` — `SocrataAdapter` Protocol +
    `bulk_fetch` convenience wrapper (concrete adapters live in
    domain packages).
- **TreatmentEvent** — supports three treatment kinds, multi-event
  panels, and non-time anchors:
  - `kind="binary"` (default) — classic DiD treatment.
  - `kind="continuous"` with `intensity=` — dose-response, treatment
    intensity (kg/ha, mg/kg, ad-spend dollars).
  - `kind="categorical"` with `arm=` — multi-arm RCT; produces
    `arm__<event_name>` columns instead of binary `treatment__<event_name>`.
  - `period_value=` for non-time panels (dose threshold,
    days-from-event), mutually exclusive with `treatment_date=`.
  - `dimension=` field replaces `geography=` (which stays as a
    backwards-compat alias).
- **Per-event columns** — multi-event panels generate
  `treatment__<event_name>` / `treated_unit__<event_name>` /
  `post__<event_name>` per event (or `arm__<event_name>` for
  categorical), plus aggregate columns. Use
  `panel.per_event_columns("event_name")` to fetch the trio for a
  specific event when fitting an engine.
- **Provenance metadata** (`PanelMetadata.provenance`) — pydantic
  `Provenance` model with `data_source`, `license`, `ethics_note`,
  `citation`, `creator`, `dataset_version`, `created_at`. Surfaces
  in METHODOLOGY tearsheet automatically. Round-trips through the
  parquet `.meta.json` sidecar.
- **Diagnostics layer** — the four required-for-v0.1 primitives:
  - `multi_index_assertions(panel)` — structural-integrity check.
  - `standardized_mean_differences(panel, ...)` — pooled-SD SMDs +
    Stuart-2010 imbalance flags.
  - `parallel_trends_plot(panel, ...)` — pre-DiD visual.
  - `residual_diagnostics(residuals, ...)` — Jarque-Bera +
    Shapiro-Wilk + (when `fitted_values=` supplied) a manual
    Breusch-Pagan via squared-residual regression.
- **Engine framework**:
  - `factor_factory.engines.EngineRegistry[E]` — generic, lazy,
    runtime-extensible.
  - `factor_factory.engines.did.DidResult` (frozen dataclass) +
    `DidEngine` Protocol + `estimate()` dispatcher returning a
    `DidResults` wrapper with `summary_table()`.
  - `factor_factory.engines.did.twfe.TwfeEngine` — TWFE adapter via
    `linearmodels.PanelOLS`, the only Phase-1 DiD adapter.
- **Jellycell integration MVP**:
  - `factor_factory.jellycell.cells.setup()` — workaround for
    [jellycell #J1](https://github.com/random-walks/jellycell/issues/10).
  - `factor_factory.jellycell.figure.from_path()` — workaround for
    [jellycell #J2](https://github.com/random-walks/jellycell/issues/11).
  - Five tearsheet renderers (`tearsheets.methodology` /
    `diagnostics` / `findings` / `manuscript` / `audit`) with Jinja2
    templates and a `<!-- tearsheet:freeze -->` marker that preserves
    below-the-marker prose across re-renders.
  - `python -m factor_factory scaffold <name>` — generates a working
    showcase skeleton (jellycell.toml, notebook stub, manuscripts,
    data plan).
  - `factor-factory` console script as a shorter alias.
- **Engine families (v0.2 brought forward into v0.1):**
  - `engines.did.callaway_santanna` — Callaway-Sant'Anna staggered-DiD
    adapter via the `differences` package. The right tool when TWFE
    suffers from negative-weights bias (Goodman-Bacon 2021).
    Auto-converts timestamp panels to integer rank-encoded periods.
    *Citation: Callaway, B., & Sant'Anna, P. H. C. (2021). Difference-
    in-differences with multiple time periods. Journal of
    Econometrics, 225(2), 200–230.*
  - `engines.survival.kaplan_meier` — non-parametric Kaplan-Meier
    survival curve with median + confidence bands via `lifelines`.
    Returns the full curve in `result.survival_curve`.
    *Citation: Kaplan, E. L., & Meier, P. (1958). Nonparametric
    estimation from incomplete observations. JASA, 53(282), 457–481.*
  - `engines.survival.cox_ph` — Cox proportional-hazards regression
    with hazard ratios, Wald p-values, 95% CIs, plus per-covariate
    Schoenfeld residual proportional-hazards test. Robust SEs
    available via `cluster=`. *Citation: Cox, D. R. (1972).
    Regression models and life-tables. JRSS:B, 34(2), 187–202.*
  - `engines.event_study.market_adjusted` — abnormal returns / CAR /
    cross-sectional t-test using never-treated units as the
    benchmark. Domain-agnostic (works for any "single-date jolt"
    analysis: M&A, FDA approvals, regulatory announcements,
    earnings). *Citation: MacKinlay, A. C. (1997). Event Studies in
    Economics and Finance. JEL, 35(1), 13–39.*
  - `engines.event_study` Result dataclass exposes per-event-time AR
    curves and per-unit cumulative abnormal returns.
- **Two Python-ecosystem gap-closers:** novel adapters that
  implement methods with no maintained Python equivalent.
  - `engines.sdid.SyntheticDidEngine` — **Synthetic
    Difference-in-Differences** (Arkhangelsky, Athey, Hirshberg,
    Imbens, Wager 2021, *American Economic Review*). Homegrown
    implementation via scipy QP for unit + time weights, weighted DiD
    for the ATT, and jackknife inference (per AER §3.4). The R
    `synthdid` package is canonical; before this commit no first-class
    Python implementation existed (only partial ports like `pysdid`).
    *Citation: Arkhangelsky, D., Athey, S., Hirshberg, D. A., Imbens,
    G. W., & Wager, S. (2021). AER, 111(12), 4088–4118.
    https://doi.org/10.1257/aer.20190159*
  - `engines.mediation.FourWayMediationEngine` — **Four-way mediation
    decomposition** (VanderWeele 2014, *Epidemiology*). Decomposes the
    total effect into Controlled Direct Effect / Reference Interaction
    / Mediated Interaction / Pure Indirect Effect, with bootstrap
    inference. The R `CMAverse` package is the reference; no
    maintained Python equivalent existed before this commit
    (`mediation` on PyPI is stale; `statsmodels.stats.mediation` only
    handles the simpler Imai-Keele-Tingley two-component decomposition).
    *Citation: VanderWeele, T. J. (2014). Epidemiology, 25(5),
    749–761. https://doi.org/10.1097/EDE.0000000000000121*
- **Cross-domain conformance fixtures** —
  `factor_factory.tests._fixtures.cross_domain` ships **thirteen**
  synthetic panels covering nearly every analytical domain:
  - `finance_event_study_panel()` — multi-outcome (returns + abnormal
    returns), business-day periods, market-cap weights.
  - `rct_longitudinal_panel()` — multi-arm categorical events,
    integer outcome (adverse-events count), IRB ethics note.
  - `agronomic_dose_response_panel()` — continuous treatment
    intensity, plot-area weights, semi-annual freq.
  - `chem_assay_panel()` — `period_kind="float"` (μM concentrations),
    no time, no treatment events.
  - `staggered_did_panel()` — three binary events at different dates
    + never-treated controls, exercises per-event columns.
  - `survival_oncology_panel()` — 200-patient cohort with
    right-censored survival, age + ECOG covariates.
  - `climate_anomaly_panel()` — station × month, temperature
    anomalies, "heat dome" regime-shift event.
  - `education_value_added_panel()` — student × quarterly
    assessment, tutoring intervention.
  - `energy_consumption_panel()` — household × month, kWh, opt-in
    rebate program.
  - `marketing_uplift_panel()` — user × week A/B test, multi-arm
    categorical (control / variant_a / variant_b), conversion outcome.
  - `macroeconomic_country_panel()` — country × year GDP growth,
    population weights, fiscal-policy event.
  - `ecology_biodiversity_panel()` — site × year species richness,
    site-area weights, conservation-program event.
  - `network_diffusion_panel()` — user × week SI cascade with seed
    cohort, spreading via random social network.
  - `sdid_block_treatment_panel()` — 50 units × 30 years with 5
    treated units adopting a policy at year 20; heterogeneous unit
    trends so vanilla DiD is biased and SDID's re-weighting earns
    its keep.
  - `mediation_panel()` — 1000-subject cross-section with binary
    treatment, continuous mediator, continuous outcome, one
    covariate; constructed with **known** ground-truth components
    (CDE=2.0, PIE=1.5, INTmed=0.45, INTref≈0.15) so the four-way
    decomposition can be sanity-checked.
- **Repo scaffolding**:
  - `pyproject.toml` with optional extras for all current + planned
    engine families: `did`, `rdd`, `scm`, `changepoint`, `stl`,
    `panel-reg`, `inequality`, `spatial`, `reporting-bias`, `hawkes`,
    `survival`, `event-study`, `het-te`, `dml`, `mediation`, `climate`,
    `diffusion`. Reserved namespaces in `engines/` for each.
  - GitHub Actions: `pytest` (3.12 + 3.13), `ruff` (lint + format
    check), `mypy` (strict).
  - **112 tests** across panel contract, diagnostics, geography, DiD
    conformance (TWFE + CS), survival (KM + Cox PH), event study,
    SDID, four-way mediation, jellycell integration, fifteen
    cross-domain fixtures, and multi-event treatment semantics.
- **Documentation**:
  - `docs/getting-started.md` — install, scaffold, build a Panel
    (with cross-domain examples for finance, RCT, ag, chem), run
    DiD, render manuscripts.
  - `docs/design-contracts.md` — the canonical data-shape contract
    factor-factory commits to.
  - `docs/supported-domains.md` — explicit matrix of supported
    domains, partial-fit domains, frontier-method extension slots,
    SDID + Four-way Mediation flagged as Python-ecosystem
    gap-closers, plus a detailed rationale for why GWAS / biobank-
    scale genetics is **deliberately** out of scope.
  - `docs/jellycell-integration.md`.
  - Per-engine docstrings include the canonical paper citation +
    DOI + reference-implementation URLs (R `synthdid`, R `CMAverse`)
    so analysts can verify the math.
  - This CHANGELOG.

### Fixed

- Tearsheet freeze marker is line-anchored. Doc text quoting the
  literal marker string no longer matches the splice regex (which
  previously caused all auto-generated content above the in-prose
  reference to be frozen as "stale" forever).

### Backwards compatibility

- `TreatmentEvent(geography=...)` and `PanelMetadata(geography=...)`
  / `outcome_col=...` accept the legacy kwargs and silently translate
  to `dimension=` and `outcome_cols=(...)`. Aliases stay through
  v1.x.

### Acceptance gate (Phase 1)

- ✅ `python -m factor_factory scaffold <name>` produces a runnable
  project that builds a Panel, estimates DiD via TWFE, and emits all
  five canonical manuscripts.
- ⏳ Downstream dogfood — a scaffolded starter showcase running
  cleanly under `jellycell run` / `render` / `lint`, with the four
  manuscripts auto-generated by `factor_factory.jellycell.tearsheets.*`
  and at least one `DidResult` produced via
  `factor_factory.engines.did.estimate(panel, methods=("twfe",))`.
  Validation happens in the consumer repo that adopts factor-factory
  first.

### Notes

- Default install ships only tidy + diagnostics + jellycell (plus
  scaffolding). `factor-factory[did]` adds linearmodels + differences
  for the TWFE + Callaway-Sant'Anna engines; `factor-factory[survival]`
  adds lifelines for KM + Cox PH; `factor-factory[event-study]` is
  dependency-free.
- Phase-2 engine fan-out is partially shipped already: CS DiD,
  Survival (KM, Cox PH), and Event Study were pulled forward into
  v0.1 since v0.1 isn't released yet. Remaining Phase-2 families
  (Sun-Abraham, BJS, rdrobust, pysyncon, ruptures, sktime/prophet,
  pyfixest, theil, esda/libpysal/spreg, reporting-bias EM, Hawkes,
  het-te causal forests, DoubleML, SDID, mediation, climate, diffusion)
  land per-release in v0.2+, one family at a time, per the
  [implementation plan](docs/og_context/02_implementation_plan.md).
- See [`docs/supported-domains.md`](docs/supported-domains.md) for
  the full matrix of which domains the framework covers today, which
  fit partially, and which are deliberately out of scope (GWAS,
  streaming, deep learning).

## [0.0.0] — Phase 0 design (2026)

- `docs/og_context/` — design rationale, architecture, implementation
  plan, per-layer specs, downstream-change roadmap, RFC template.
- LICENSE (MIT), `pyproject.toml` placeholder, `README.md`,
  `AGENTS.md`, `CLAUDE.md` (delegating to AGENTS.md).

[unreleased]: https://github.com/random-walks/factor-factory/compare/v1.1.1...HEAD
[1.1.1]: https://github.com/random-walks/factor-factory/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/random-walks/factor-factory/compare/v1.0.3...v1.1.0
[1.0.3]: https://github.com/random-walks/factor-factory/compare/v1.0.2...v1.0.3
[1.0.2]: https://github.com/random-walks/factor-factory/compare/v1.0.0...v1.0.2
[1.0.1]: https://github.com/random-walks/factor-factory/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/random-walks/factor-factory/compare/v0.1.0...v1.0.0
[0.1.0]: https://github.com/random-walks/factor-factory/releases/tag/v0.1.0
[0.0.0]: https://github.com/random-walks/factor-factory/commits/v0.0.0
