"""Sun-Abraham (2021) interaction-weighted staggered-DiD adapter.

Sun & Abraham (2021) construct an event-study estimator that is robust
to heterogeneous treatment effects across cohorts. Their estimator is
a weighted average of cohort × event-time specific ATT(g, e), with
weights equal to the sample share of cohort g at event-time e.

Relationship to Callaway-Sant'Anna
----------------------------------
Sun-Abraham's interaction-weighted estimator (IW) and Callaway-
Sant'Anna's event-study aggregation coincide under standard
assumptions (never-treated as control, doubly-robust estimation).
This adapter wraps :class:`differences.ATTgt` — the same upstream used
by :class:`CallawaySantannaEngine` — but uses the ``event`` aggregation
that matches Sun-Abraham's IW estimator instead of the ``simple``
aggregation used by the CS adapter.

For cases where they diverge (always-treated units, specific weighting
choices), the SA-specific paths are documented in the fit() docstring.

References
----------
Sun, L., & Abraham, S. (2021). Estimating dynamic treatment effects
in event studies with heterogeneous treatment effects. *Journal of
Econometrics*, 225(2), 175-199.
https://doi.org/10.1016/j.jeconom.2020.09.006

Reference implementation: Stata ``eventstudyinteract`` package; R
``fixest::sunab``. No canonical Python package as of late 2025 — this
adapter reuses ``differences.ATTgt`` with the event-study aggregation
that matches SA under standard assumptions.
"""

from __future__ import annotations

from typing import Any

from ...tidy.panel import Panel
from ._base import DidResult
from ._inference import UNIT_LEVEL, normal_ci_p
from .callaway_santanna import _fit_attgt, _get_cell, _resolve_se


class SunAbrahamEngine:
    """Sun-Abraham (2021) interaction-weighted estimator.

    Wraps :class:`differences.ATTgt` with event-study aggregation.
    Expects the same Panel shape as CS (staggered-rollout DiD with
    ``TreatmentEvent`` set + ``period_kind`` ∈ {'timestamp', 'integer'}).

    The reported ATT is the equal-weight average of the post-treatment
    event-time effects. Its SE comes from the joint influence function
    (``differences``' ``overall=True`` event aggregation), clustered by
    unit for ``cluster=None`` / ``"unit_id"`` and by the named column
    otherwise (units must nest in clusters). Before 1.1.0 the SE treated
    the event-time estimates as independent and ignored ``cluster=``.
    """

    name = "sa"

    def fit(
        self,
        panel: Panel,
        *,
        outcome: str,
        treatment: str = "treatment",  # unused; kept for Protocol parity
        cluster: str | None = None,
        est_method: str = "dr",
        control_group: str = "never_treated",
        boot_iterations: int = 0,
        **_engine_specific_kwargs: Any,
    ) -> DidResult:
        try:
            from differences import ATTgt
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "SunAbrahamEngine requires the `differences` package. "
                "Install via `pip install factor-factory[did]`."
            ) from exc

        if not panel.treatment_events:
            raise ValueError(
                "SunAbrahamEngine requires panel.treatment_events to construct per-unit cohorts."
            )
        if panel.period_kind not in ("timestamp", "integer"):
            raise ValueError(
                "SunAbrahamEngine requires period_kind in {'timestamp', "
                f"'integer'}}; got {panel.period_kind!r}."
            )

        attgt, df, _cohort, units_sorted = _fit_attgt(
            panel,
            ATTgt,
            outcome=outcome,
            est_method=est_method,
            control_group=control_group,
            boot_iterations=boot_iterations,
        )

        # Event-study aggregation: the per-event-time curve (kept in meta,
        # pre-treatment coefficients are the parallel-trends placebo
        # checks) and its overall summary, the equal-weight average of
        # the post-treatment (e >= 0) event-time effects. The overall
        # SE comes from the joint influence function, so it accounts
        # for the correlation between event-time estimates.
        agg = attgt.aggregate(type_of_aggregation="event")
        overall = attgt.aggregate(type_of_aggregation="event", overall=True)
        row = overall.iloc[0]
        att = float(_get_cell(row, "ATT"))
        se, se_method, n_clusters = _resolve_se(
            panel,
            attgt,
            units_sorted,
            attr="event_overall",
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
                "aggregation": "sun_abraham_iw",
                "n_event_times": len(agg),
                "upstream": "differences.ATTgt event-study aggregation",
                "cluster": cluster if cluster is not None else UNIT_LEVEL,
                "n_clusters": n_clusters,
                "se_method": se_method,
            },
            meta={"event_study_curve": agg.to_dict(orient="records")},
        )
