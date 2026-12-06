"""Staggered-DiD panels with cluster-correlated errors, for SE tests.

Treatment is assigned at the cluster level and every cluster gets a
cluster x period shock, so cell-level or unit-level SEs understate the
sampling variance and only cluster-robust SEs reach nominal coverage.
The true estimands are returned alongside the panel so coverage can be
checked against known truth.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ...tidy import Panel, TreatmentEvent
from ...tidy.contracts import PanelMetadata
from ...tidy.panel import _attach_treatment_columns


@dataclass(frozen=True)
class ClusteredDidDraw:
    panel: Panel
    att_cells: float  # mean effect over treated cells (BJS, CS 'simple')
    att_event: float  # equal-weight mean of post event-time effects (SA)


def clustered_staggered_panel(
    seed: int,
    *,
    n_clusters: int = 30,
    units_per_cluster: int = 4,
    n_periods: int = 16,
    cohorts: tuple[int, ...] = (5, 9, 13),
    heterogeneous: bool = True,
    cluster_shock_sd: float = 1.0,
    unit_ar: float = 0.5,
) -> ClusteredDidDraw:
    """One draw of a cluster-assigned staggered rollout.

    Clusters are split evenly across ``cohorts`` plus a never-treated
    group (fixed design; only the errors are redrawn per ``seed``).
    Outcome: ``y_it = a_i + l_t + m_ct + u_it + tau_it * D_it`` with a
    cluster x period shock ``m_ct`` and AR(1) unit noise ``u_it``.
    With ``heterogeneous=True`` the effect varies by cohort and event
    time, ``tau = 1 + 0.5 * k + 0.15 * e`` for cohort index ``k``.
    """
    rng = np.random.default_rng(seed)
    groups = len(cohorts) + 1
    cluster_cohort = {
        c: (cohorts[c % groups] if c % groups < len(cohorts) else None) for c in range(n_clusters)
    }

    rows = []
    treated_cells: list[tuple[int, int, float]] = []  # (cohort, e, tau)
    time_fe = rng.normal(0, 1, n_periods)
    shock = rng.normal(0, cluster_shock_sd, (n_clusters, n_periods))
    for c in range(n_clusters):
        g = cluster_cohort[c]
        for j in range(units_per_cluster):
            unit = f"C{c:03d}U{j}"
            a_i = rng.normal(0, 1)
            u = rng.normal(0, 1)
            for t in range(n_periods):
                if t > 0:
                    u = unit_ar * u + np.sqrt(1 - unit_ar**2) * rng.normal(0, 1)
                tau = 0.0
                if g is not None and t >= g:
                    e = t - g
                    k = cohorts.index(g)
                    tau = (1.0 + 0.5 * k + 0.15 * e) if heterogeneous else 2.0
                    treated_cells.append((g, e, tau))
                y = 10.0 + a_i + time_fe[t] + shock[c, t] + u + tau
                rows.append({"unit_id": unit, "period": t, "outcome": y, "cl": c})

    df = pd.DataFrame(rows).set_index(["unit_id", "period"]).sort_index()
    cells = pd.DataFrame(treated_cells, columns=["g", "e", "tau"])
    att_cells = float(cells["tau"].mean())
    att_event = float(cells.groupby("e")["tau"].mean().mean())

    events = tuple(
        TreatmentEvent(
            name=f"cohort_{g}",
            treated_units=tuple(
                f"C{c:03d}U{j}"
                for c in range(n_clusters)
                if cluster_cohort[c] == g
                for j in range(units_per_cluster)
            ),
            period_value=g,
            dimension="unit",
        )
        for g in cohorts
    )
    metadata = PanelMetadata(
        outcome_cols=("outcome",),
        period_kind="integer",
        freq=None,
        dimension="unit",
        treatment_events=events,
        record_count=len(df),
    )
    df = _attach_treatment_columns(df, events, period_kind="integer")
    return ClusteredDidDraw(Panel(df.sort_index(), metadata), att_cells, att_event)
