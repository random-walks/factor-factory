"""``cluster=`` must change DiD standard errors, and correctly.

In 1.0.3 and earlier, ``cs``, ``sa`` and ``bjs`` accepted ``cluster=``
and ignored it, and ``twfe`` clustered by unit whatever column was
named. These tests fail on that behaviour.
"""

from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd
import pytest

from factor_factory.engines.did import estimate, registry
from factor_factory.engines.did._inference import cluster_se_from_influence
from factor_factory.tests._fixtures.clustered_did import clustered_staggered_panel
from factor_factory.tidy import Panel

needs_differences = pytest.mark.skipif(
    "cs" not in registry.available(), reason="needs factor-factory[did]"
)
needs_linearmodels = pytest.mark.skipif(
    "twfe" not in registry.available(), reason="needs factor-factory[did]"
)


@pytest.fixture(scope="module")
def draw():  # type: ignore[no-untyped-def]
    return clustered_staggered_panel(1)


def _with_column(panel: Panel, name: str, values: np.ndarray) -> Panel:
    df = panel.df.copy()
    df[name] = values
    return Panel(df, panel.metadata)


# ─── cluster= is honoured ──────────────────────────────────────────────


@pytest.mark.parametrize(
    "method",
    [
        "bjs",
        pytest.param("cs", marks=needs_differences),
        pytest.param("sa", marks=needs_differences),
        pytest.param("twfe", marks=needs_linearmodels),
    ],
)
def test_cluster_column_changes_se(draw, method: str) -> None:  # type: ignore[no-untyped-def]
    """Clustering on the coarse column must give a different (here larger) SE."""
    unit = estimate(draw.panel, methods=(method,), cluster="unit_id")[0]
    coarse = estimate(draw.panel, methods=(method,), cluster="cl")[0]
    assert coarse.att == pytest.approx(unit.att)
    assert coarse.se > unit.se * 1.05
    assert coarse.diagnostics is not None
    assert coarse.diagnostics["cluster"] == "cl"


@pytest.mark.parametrize(
    "method",
    [
        "bjs",
        pytest.param("cs", marks=needs_differences),
        pytest.param("sa", marks=needs_differences),
        pytest.param("twfe", marks=needs_linearmodels),
    ],
)
def test_unknown_cluster_column_raises(draw, method: str) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValueError, match="no_such_column"):
        estimate(draw.panel, methods=(method,), cluster="no_such_column")


@pytest.mark.parametrize("method", [pytest.param(m, marks=needs_differences) for m in ("cs", "sa")])
def test_time_varying_cluster_rejected_for_influence_function_engines(draw, method: str) -> None:  # type: ignore[no-untyped-def]
    periods = draw.panel.df.index.get_level_values("period").to_numpy()
    panel = _with_column(draw.panel, "bad", periods % 2)
    with pytest.raises(ValueError, match="varies within unit"):
        estimate(panel, methods=(method,), cluster="bad")


# ─── cross-checks against references ────────────────────────────────────


@needs_linearmodels
def test_twfe_cluster_matches_statsmodels(draw) -> None:  # type: ignore[no-untyped-def]
    """TWFE cluster SE matches statsmodels' dummy-variable OLS cluster SE.

    statsmodels applies G/(G-1) * (N-1)/(N-K); ``linearmodels`` applies a
    similar N/(N-K) term for the absorbed effects but no G/(G-1). The
    ratio is therefore sqrt(G/(G-1)) up to a one-parameter difference
    in how K is counted (well under 0.1% here).
    """
    smf = pytest.importorskip("statsmodels.formula.api")
    homog = clustered_staggered_panel(7, heterogeneous=False)
    ours = registry["twfe"].fit(homog.panel, outcome="outcome", cluster="cl")
    df = homog.panel.df.reset_index()
    ref = smf.ols("outcome ~ treatment + C(unit_id) + C(period)", data=df).fit(
        cov_type="cluster", cov_kwds={"groups": df["cl"]}
    )
    g = df["cl"].nunique()
    assert ours.att == pytest.approx(float(ref.params["treatment"]), rel=1e-9)
    assert float(ref.bse["treatment"]) / ours.se == pytest.approx(math.sqrt(g / (g - 1)), rel=1e-3)


@pytest.mark.parametrize("method", [pytest.param(m, marks=needs_differences) for m in ("cs", "sa")])
def test_singleton_clusters_reproduce_upstream_unit_se(draw, method: str) -> None:  # type: ignore[no-untyped-def]
    """Clustering on a copy of unit_id = upstream unit-level SE x sqrt(n/(n-1))."""
    unit_ids = draw.panel.df.index.get_level_values("unit_id").to_numpy()
    panel = _with_column(draw.panel, "unit_copy", unit_ids)
    upstream = estimate(panel, methods=(method,))[0].se
    ours = estimate(panel, methods=(method,), cluster="unit_copy")[0].se
    n = len(pd.unique(unit_ids))
    assert ours / upstream == pytest.approx(math.sqrt(n / (n - 1)), rel=1e-9)


@needs_differences
def test_influence_function_rows_map_to_the_right_units(draw) -> None:  # type: ignore[no-untyped-def]
    """Shift one unit's post-period outcomes; its IF entry must be the largest."""
    from differences import ATTgt

    from factor_factory.engines.did.callaway_santanna import (
        _aggregated_influence_function,
        _fit_attgt,
    )

    df = draw.panel.df.copy()
    target = "C017U2"  # cluster 17 -> cohort 9
    df.loc[(target, slice(9, None)), "outcome"] += 50.0
    panel = Panel(df, draw.panel.metadata)
    attgt, _, _, units = _fit_attgt(
        panel,
        ATTgt,
        outcome="outcome",
        est_method="dr",
        control_group="not_yet_treated",
        boot_iterations=0,
    )
    attgt.aggregate("simple")
    psi, codes = _aggregated_influence_function(attgt, "simple")
    assert units[codes[int(np.argmax(np.abs(psi)))]] == target


def test_bjs_variance_matches_dense_reference() -> None:
    """BJS SE equals a direct dummy-matrix implementation of Thm 3 (no leave-out)."""
    d = clustered_staggered_panel(
        3, n_clusters=12, units_per_cluster=2, n_periods=8, cohorts=(3, 5)
    )
    ours = registry["bjs"].fit(d.panel, outcome="outcome", cluster="cl", leave_out=False)

    df = d.panel.df.reset_index()
    y = df["outcome"].to_numpy()
    w = df["treatment"].to_numpy() > 0
    z = pd.get_dummies(df[["unit_id"]].astype(str)).to_numpy(float)
    z = np.hstack([z, pd.get_dummies(df["period"].astype(str)).to_numpy(float)[:, 1:]])
    z0, z1 = z[~w], z[w]
    beta = np.linalg.lstsq(z0, y[~w], rcond=None)[0]
    tau = y[w] - z1 @ beta
    w1 = np.full(w.sum(), 1.0 / w.sum())
    v = np.zeros(len(y))
    v[w] = w1
    v[~w] = -z0 @ np.linalg.pinv(z0.T @ z0) @ z1.T @ w1
    eps = np.zeros(len(y))
    eps[~w] = y[~w] - z0 @ beta
    cohort = df[w].groupby("unit_id")["period"].transform("min").to_numpy()
    grp = pd.Series(tau).groupby([cohort, df.loc[w, "period"].to_numpy()]).transform("mean")
    eps[w] = tau - grp.to_numpy()
    scores = pd.Series(v * eps).groupby(df["cl"].to_numpy()).sum().to_numpy()

    assert ours.att == pytest.approx(float(tau.mean()), rel=1e-9)
    assert ours.se == pytest.approx(float(np.sqrt(np.sum(scores**2))), rel=1e-8)


def test_cluster_se_from_influence_basic() -> None:
    psi = np.array([1.0, -1.0, 2.0, -2.0])
    # Two clusters whose sums cancel -> SE 0; singletons -> sqrt(4/3 * 10) / 4.
    assert cluster_se_from_influence(psi, np.array([0, 0, 1, 1])) == 0.0
    assert cluster_se_from_influence(psi, np.arange(4)) == pytest.approx(math.sqrt(4 / 3 * 10) / 4)


# ─── coverage against known truth ───────────────────────────────────────


def test_bjs_cluster_coverage_monte_carlo() -> None:
    """Cluster-correlated errors: clustered BJS covers ~95%; the 1.0.3 SE did not.

    200 draws of a 30-cluster staggered panel with cluster x period
    shocks. The full study (1,000 draws, all engines) is in the 1.1.0
    CHANGELOG entry; this keeps a cheap guard in the suite.
    """
    hits = 0
    reps = 200
    for seed in range(reps):
        d = clustered_staggered_panel(5000 + seed)
        r = registry["bjs"].fit(d.panel, outcome="outcome", cluster="cl")
        hits += abs(r.att - d.att_cells) <= 1.96 * r.se
    coverage = hits / reps
    assert 0.88 <= coverage <= 0.99, coverage


# ─── engines that can't cluster say so ──────────────────────────────────


def test_sdid_rejects_coarse_cluster() -> None:
    from factor_factory.engines.sdid import registry as sdid_registry
    from factor_factory.tests._fixtures.cross_domain import staggered_did_panel

    panel = staggered_did_panel()
    with pytest.raises(ValueError, match="does not support cluster"):
        sdid_registry["sdid"].fit(panel, outcome="outcome", cluster="borough")


def test_kaplan_meier_warns_on_cluster() -> None:
    pytest.importorskip("lifelines")
    from factor_factory.engines.survival import registry as surv_registry
    from factor_factory.tests._fixtures.cross_domain import survival_oncology_panel

    panel = survival_oncology_panel()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        with pytest.warns(UserWarning, match="ignores cluster"):
            surv_registry["kaplan_meier"].fit(panel, cluster="site")
