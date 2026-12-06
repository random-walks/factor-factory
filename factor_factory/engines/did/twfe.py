"""Two-way fixed-effects DiD adapter via ``linearmodels.PanelOLS``.

The TWFE estimator is the workhorse single-engine baseline. With
two-way FE and clustered SEs it recovers the canonical DiD coefficient
in the no-staggered-rollout case (and the negative-weights average in
the staggered-rollout case — see Goodman-Bacon 2021 for caveats).
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from ...tidy.panel import Panel
from ._base import DidResult
from ._inference import PERIOD_LEVEL, UNIT_LEVEL, cluster_series


class TwfeEngine:
    """Two-way fixed-effects DiD via ``linearmodels.PanelOLS``.

    Citation: Wooldridge 2010 (Econometric Analysis of Cross Section
    and Panel Data, ch. 10) — the canonical TWFE write-up.

    Standard errors: ``cluster=None`` gives heteroskedasticity-robust
    (White) SEs. ``cluster="unit_id"`` clusters by unit,
    ``cluster="period"`` by period, and any other column name clusters
    on that column's values (one-way, via ``linearmodels``'
    ``clusters=`` argument). Before 1.1.0 any non-``None`` value
    clustered by unit regardless of the column named.
    """

    name = "twfe"

    def fit(
        self,
        panel: Panel,
        *,
        outcome: str,
        treatment: str = "treatment",
        cluster: str | None = None,
        **_engine_specific_kwargs: Any,
    ) -> DidResult:
        try:
            from linearmodels.panel import PanelOLS
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "TwfeEngine requires the `linearmodels` package. "
                "Install via `pip install factor-factory[did]`."
            ) from exc

        df = panel.df
        if outcome not in df.columns:
            raise ValueError(f"Panel missing outcome column '{outcome}'.")
        if treatment not in df.columns:
            raise ValueError(
                f"Panel missing treatment column '{treatment}'. "
                "Build the panel with treatment_events= or pre-compute the column."
            )

        y = df[[outcome]]
        x = df[[treatment]]

        cov_kwargs: dict[str, Any]
        if cluster is None:
            cov_kwargs = {"cov_type": "robust"}
        elif cluster == UNIT_LEVEL:
            cov_kwargs = {"cov_type": "clustered", "cluster_entity": True}
        elif cluster == PERIOD_LEVEL:
            cov_kwargs = {"cov_type": "clustered", "cluster_time": True}
        else:
            labels = cluster_series(df, cluster)
            codes, _ = pd.factorize(labels)
            cov_kwargs = {
                "cov_type": "clustered",
                "clusters": pd.DataFrame({cluster: codes}, index=df.index),
            }

        model = PanelOLS(y, x, entity_effects=True, time_effects=True)
        result = model.fit(**cov_kwargs)

        att = float(result.params[treatment])
        se = float(result.std_errors[treatment])
        # linearmodels uses 'lower'/'upper' column names. Go through
        # .to_numpy() so the scalars type-check under both pandas-stubs 2.x
        # and 3.x (3.x types Series.iloc[int] as `Any | Series`).
        ci = result.conf_int().loc[treatment].to_numpy()
        lo = float(ci[0])
        hi = float(ci[1])
        p = float(result.pvalues[treatment])
        n = int(result.nobs)

        return DidResult(
            method=self.name,
            att=att,
            se=se,
            ci_95=(lo, hi),
            p_value=p,
            n=n,
            diagnostics={
                "cov_type": cov_kwargs["cov_type"],
                "cluster": cluster,
                "r_squared": float(result.rsquared),
                "r_squared_within": float(result.rsquared_within),
            },
            meta={"raw_summary": str(result.summary)},
        )
