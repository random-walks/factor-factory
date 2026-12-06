"""Callaway-Sant'Anna staggered DiD adapter via the ``differences`` package.

The TWFE estimator collapses negatively-weighted forbidden comparisons
under staggered rollout (Goodman-Bacon 2021). Callaway-Sant'Anna (2021)
estimates ATT(g, t) by cohort × event-time, then aggregates without
contamination. This adapter is the right tool whenever a panel has
multiple treatment events at different dates.

Citation: Callaway, B., & Sant'Anna, P. H. C. (2021). Difference-in-
differences with multiple time periods. Journal of Econometrics, 225(2),
200–230.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ...tidy.panel import Panel
from ._base import DidResult
from ._inference import (
    UNIT_LEVEL,
    cluster_se_from_influence,
    normal_ci_p,
    unit_cluster_codes,
)


class CallawaySantannaEngine:
    """Staggered-rollout DiD via Callaway & Sant'Anna 2021.

    Wraps :class:`differences.ATTgt`. Constructs a per-unit cohort
    column from the panel's ``TreatmentEvent`` set (the earliest
    treatment date for each unit). Fits with ``est_method='dr'``
    (doubly-robust) by default; pass ``est_method=...`` kwarg to
    override.

    Standard errors: ``cluster=None`` or ``"unit_id"`` uses the
    upstream ``differences`` SE, which is clustered at the unit level
    (each unit's influence function is one observation), as in R
    ``did``. Any other column gives a cluster-robust SE from the
    aggregated influence function summed within clusters, with a
    ``G/(G-1)`` correction; units must nest in clusters. Before 1.1.0
    ``cluster=`` was silently ignored.

    Period handling: ``differences`` requires either pure-integer or
    pure-datetime time / cohort dtypes. Timestamp panels are
    automatically rank-encoded to integers before passing through
    (each unique period becomes ``0, 1, 2, ...``); float / ordinal
    panels raise.
    """

    name = "cs"

    def fit(
        self,
        panel: Panel,
        *,
        outcome: str,
        treatment: str = "treatment",  # unused; kept for Protocol parity
        cluster: str | None = None,
        est_method: str = "dr",
        control_group: str = "not_yet_treated",
        boot_iterations: int = 0,
        **_engine_specific_kwargs: Any,
    ) -> DidResult:
        try:
            from differences import ATTgt
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "CallawaySantannaEngine requires the `differences` package. "
                "Install via `pip install factor-factory[did]`."
            ) from exc

        if not panel.treatment_events:
            raise ValueError(
                "CallawaySantannaEngine requires panel.treatment_events to "
                "construct per-unit cohorts. Build the panel with "
                "treatment_events=(...) or use TwfeEngine for events-free panels."
            )
        if panel.period_kind not in ("timestamp", "integer"):
            raise ValueError(
                "CallawaySantannaEngine requires period_kind in {'timestamp', "
                f"'integer'}}; got {panel.period_kind!r}. Continuous-period "
                "(dose-response) panels need a different estimator."
            )

        attgt, df, cohort, units_sorted = _fit_attgt(
            panel,
            ATTgt,
            outcome=outcome,
            est_method=est_method,
            control_group=control_group,
            boot_iterations=boot_iterations,
        )
        agg = attgt.aggregate(type_of_aggregation="simple")
        # `differences` returns a single-row DataFrame for type='simple'
        # with multi-index columns ('SimpleAggregation', metric)
        row = agg.iloc[0]
        att = float(_get_cell(row, "ATT"))
        se, se_method, n_clusters = _resolve_se(
            panel,
            attgt,
            units_sorted,
            attr="simple",
            cluster=cluster,
            upstream_se=float(_get_cell(row, "std_error")),
            boot_iterations=boot_iterations,
        )
        ci, p_value = normal_ci_p(att, se)

        return DidResult(
            method=self.name,
            att=att,
            se=se,
            ci_95=ci,
            p_value=p_value,
            n=int(len(df)),
            diagnostics={
                "est_method": est_method,
                "control_group": control_group,
                "n_cohorts": int(cohort.dropna().nunique()),
                "cluster": cluster if cluster is not None else UNIT_LEVEL,
                "n_clusters": n_clusters,
                "se_method": se_method,
            },
            meta={"raw_aggregate": agg.to_dict(orient="records")},
        )


def _fit_attgt(
    panel: Panel,
    attgt_cls: Any,
    *,
    outcome: str,
    est_method: str,
    control_group: str,
    boot_iterations: int,
) -> tuple[Any, pd.DataFrame, pd.Series, list[Any]]:
    """Build the outcome + cohort frame and fit ``differences.ATTgt`` on it.

    Shared by the CS and SA adapters. Clustering is *not* passed to
    ``differences``: its non-entity ``cluster_var`` path fails on
    current pandas / numpy (0.3.0), so coarser clustering is applied
    afterwards from the aggregated influence function (see
    :func:`_resolve_se`).
    """
    df, period_to_int = _rank_encode_periods(panel)
    cohort = _derive_cohort_column(panel, period_to_int)
    # Pass ATTgt only the outcome + cohort. Extra columns (per-event
    # treatment masks, etc.) confuse `differences`' internal column
    # filtering on certain panel shapes.
    df = pd.DataFrame({outcome: df[outcome], "cohort": cohort.values}, index=df.index)
    # Encode units as 0..n-1 in sorted order ourselves, so influence-function
    # rows can be mapped back to units (``differences`` would otherwise
    # recode string ids to category codes internally).
    raw_units = df.index.get_level_values("unit_id")
    units_sorted = sorted(pd.unique(raw_units))
    unit_code = {u: k for k, u in enumerate(units_sorted)}
    df.index = pd.MultiIndex.from_arrays(
        [
            np.asarray([unit_code[u] for u in raw_units], dtype=np.int64),
            df.index.get_level_values("period"),
        ],
        names=["unit_id", "period"],
    )
    attgt = attgt_cls(data=df, cohort_column="cohort")
    attgt.fit(
        formula=f"{outcome} ~ 1",
        est_method=est_method,
        control_group=control_group,
        boot_iterations=boot_iterations,
        progress_bar=False,
    )
    return attgt, df, cohort, units_sorted


def _resolve_se(
    panel: Panel,
    attgt: Any,
    units_sorted: list[Any],
    *,
    attr: str,
    cluster: str | None,
    upstream_se: float,
    boot_iterations: int,
) -> tuple[float, str, int]:
    """Pick the SE for an aggregated CS / SA estimate.

    ``cluster=None`` or ``"unit_id"``: the upstream SE, which is already
    clustered at the unit level (analytic influence-function SE, or the
    multiplier bootstrap when ``boot_iterations > 0``).

    Any other column: the cluster-robust SE from summing the aggregated
    influence function within clusters. The cluster must be constant
    within unit. Returns ``(se, se_method, n_clusters)``.
    """
    n_units = int(panel.df.index.get_level_values(UNIT_LEVEL).nunique())
    if cluster is None or cluster == UNIT_LEVEL:
        method = (
            f"unit-level multiplier bootstrap ({boot_iterations} draws)"
            if boot_iterations
            else "unit-level analytic influence function"
        )
        return upstream_se, method, n_units

    psi, if_codes_raw = _aggregated_influence_function(attgt, attr)
    if_units = [units_sorted[k] for k in if_codes_raw]
    units, codes = unit_cluster_codes(panel.df, cluster)
    unit_to_code = dict(zip(units.tolist(), codes.tolist(), strict=True))
    try:
        if_codes = np.asarray([unit_to_code[u] for u in if_units], dtype=int)
    except KeyError as exc:  # pragma: no cover - defensive
        raise RuntimeError(f"Unit {exc} in the influence function has no cluster.") from exc
    if_codes = pd.factorize(if_codes)[0]
    se = cluster_se_from_influence(psi, if_codes)
    return se, f"cluster-robust analytic influence function ({cluster})", int(if_codes.max()) + 1


def _aggregated_influence_function(attgt: Any, attr: str) -> tuple[np.ndarray, list[int]]:
    """Per-unit influence function of an aggregated ``differences`` estimate.

    Reads ``differences``' internal result dict, so it is checked
    defensively: if the layout changes, raise rather than return a
    wrong SE.
    """
    try:
        inst = attgt._result_dict["full_sample"]["aggregate_inst"]
        nt = getattr(inst, attr)[0]
        raw = nt.influence_func
        data_matrix = attgt._data_matrix
    except (AttributeError, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(
            "Could not read the influence function from `differences` to compute "
            "cluster-robust SEs; this `differences` version is not supported. "
            "Use cluster=None / 'unit_id', or pin differences==0.3.0."
        ) from exc
    psi = np.asarray(raw.toarray() if hasattr(raw, "toarray") else raw, dtype=float).ravel()
    # `differences` orders influence-function rows like groupby(entity):
    # sorted entity codes (ours, from `_fit_attgt`).
    if_units = sorted(int(u) for u in pd.unique(data_matrix.index.get_level_values(0)))
    if len(if_units) != psi.shape[0]:
        raise RuntimeError(
            f"`differences` influence function has {psi.shape[0]} rows for "
            f"{len(if_units)} units; cannot cluster."
        )
    return psi, if_units


def _rank_encode_periods(panel: Panel) -> tuple[pd.DataFrame, dict[Any, int]]:
    """Rank-encode the panel's period axis to int (0, 1, 2, ...).

    Returns the rewritten DataFrame and a mapping from original period
    value to integer rank. Used to satisfy ``differences``' requirement
    that time + cohort columns share dtype (int or datetime).
    """
    df = panel.df.copy()
    periods = df.index.get_level_values("period").unique().sort_values()
    mapping = {p: i for i, p in enumerate(periods)}
    int_periods = df.index.get_level_values("period").map(mapping)
    df.index = pd.MultiIndex.from_arrays(
        [df.index.get_level_values("unit_id"), int_periods],
        names=["unit_id", "period"],
    )
    return df, mapping


def _derive_cohort_column(panel: Panel, period_to_int: dict[Any, int]) -> pd.Series:
    """For each unit, the integer period of earliest treatment across events.

    Units never treated by any event get NaN. The mapping argument
    converts each event's treatment_date / period_value to the same
    rank-encoded integer space as the data.
    """
    cohort_map: dict[Any, float] = {}
    for ev in panel.treatment_events:
        anchor: Any
        if ev.treatment_date is not None:
            anchor = pd.Timestamp(ev.treatment_date)
        else:
            anchor = ev.period_value
        # Find the earliest panel-period >= anchor
        anchor_int = _resolve_anchor_to_int(anchor, period_to_int)
        if anchor_int is None:
            continue  # event never lands inside the panel window
        for unit in ev.treated_units:
            existing = cohort_map.get(unit)
            if existing is None or anchor_int < existing:
                cohort_map[unit] = float(anchor_int)
    unit_ids = panel.df.index.get_level_values("unit_id")
    return pd.Series(
        [cohort_map.get(u, np.nan) for u in unit_ids],
        index=panel.df.index,
        name="cohort",
        dtype="float64",
    )


def _resolve_anchor_to_int(anchor: Any, mapping: dict[Any, int]) -> int | None:
    """Find the smallest period in the mapping that is >= anchor."""
    sorted_periods = sorted(mapping.keys())
    for p in sorted_periods:
        if p >= anchor:
            return mapping[p]
    return None


def _get_cell(row: pd.Series, name: str, default: float | None = None) -> float:
    """Read a cell from a (possibly multi-index) summary row by leaf name."""
    for key in row.index:
        if isinstance(key, tuple):
            if name in key:
                return float(row[key])
        elif key == name:
            return float(row[key])
    if default is not None:
        return float(default)
    raise KeyError(f"{name!r} not found in CS summary row (keys: {list(row.index)})")
