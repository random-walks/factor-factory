"""Borusyak-Jaravel-Spiess (BJS) imputation-based DiD adapter.

BJS (2024) fits a fixed-effects regression on **untreated cells only**,
imputes counterfactual outcomes for treated cells, and estimates the
ATT as the mean gap. Robust to heterogeneous treatment effects and
arbitrary rollout patterns; estimator is asymptotically efficient
under homoskedasticity.

Relationship to TWFE
--------------------
TWFE pools treated and untreated cells in the fixed-effects regression,
which introduces the Goodman-Bacon (2021) negative-weight problem
under staggered rollout. BJS sidesteps this by fitting the FE model
on untreated data only, then using the estimated unit- and time-fixed-
effects to impute Ŷ(0) for treated cells. The ATT is the simple mean
of Y - Ŷ(0) over treated cells.

Inference
---------
Standard errors follow BJS (2024), Theorem 3 and Appendix A.6. The
estimator is linear in the outcomes, ``τ̂ = Σ_it v_it Y_it``, with
``v_it = 1/N₁`` on treated cells and ``v_it = -z_it'(Z₀'Z₀)⁻Z₁'w₁`` on
untreated cells (the weight each untreated cell gets through the
imputation step). The conservative cluster-robust variance is

    Var̂(τ̂) = Σ_c ( Σ_{it ∈ c} v_it ε̃_it )²

where ``ε̃_it`` is the first-step FE residual on untreated cells and
``τ̂_it - τ̃_it`` on treated cells, with ``τ̃_it`` the average treatment
effect of the cell's cohort × period group. By default ``τ̃_it`` is the
leave-out average that excludes the cell's own cluster (BJS Appendix
A.6), which avoids the downward bias of the plain group mean when
groups are small. This is the same variance Stata's ``did_imputation``
reports (with its ``leaveout`` option when ``leave_out=True``).

``cluster=None`` clusters by unit, matching ``did_imputation``'s
default. Pass a column name (or ``"period"``) to cluster at another
level. Cells are never treated as independent.

References
----------
Borusyak, K., Jaravel, X., & Spiess, J. (2024). Revisiting event-study
designs: Robust and efficient estimation. *Review of Economic Studies*,
91(6), 3253-3285. https://doi.org/10.1093/restud/rdae007

Reference Stata implementation: ``did_imputation``
(https://github.com/borusyak/did_imputation). No canonical Python port;
this adapter solves the untreated-cells FE regression from its normal
equations with numpy.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd

from ...tidy.panel import Panel
from ._base import DidResult
from ._inference import UNIT_LEVEL, cluster_series, normal_ci_p


class BorusyakJaravelSpiessEngine:
    """BJS 2024 imputation-based DiD estimator with cluster-robust SEs."""

    name = "bjs"

    def fit(
        self,
        panel: Panel,
        *,
        outcome: str,
        treatment: str = "treatment",
        cluster: str | None = None,
        leave_out: bool = True,
        **_engine_specific_kwargs: Any,
    ) -> DidResult:
        """Fit BJS and return the ATT with a cluster-robust SE.

        Parameters
        ----------
        cluster:
            Column (or index level) to cluster on. ``None`` (default)
            clusters by ``unit_id``. Cells are never treated as
            independent.
        leave_out:
            Use the leave-own-cluster-out group average for ``τ̃_it`` in
            the treated-cell residuals (BJS Appendix A.6). Default
            ``True``. ``False`` gives the plain group mean, which can
            understate the SE when cohort × period groups are small.
        """
        df = panel.df
        if treatment not in df.columns:
            raise ValueError(
                f"BJS requires a {treatment!r} column on the panel; "
                f"build the Panel with treatment_events so the column is attached."
            )
        if outcome not in df.columns:
            raise ValueError(f"Outcome column {outcome!r} not found on panel.")

        cluster_name = cluster if cluster is not None else UNIT_LEVEL
        cl_labels = cluster_series(df, cluster_name).to_numpy()

        reset = df.reset_index()
        y = reset[outcome].to_numpy(dtype=float)
        w = reset[treatment].to_numpy(dtype=float) > 0  # binary treated-cell mask
        units = reset["unit_id"].to_numpy()
        periods = reset["period"].to_numpy()

        keep = np.isfinite(y)
        if not keep.all():
            y, w, units, periods, cl_labels = (
                y[keep],
                w[keep],
                units[keep],
                periods[keep],
                cl_labels[keep],
            )

        if not w.any():
            raise ValueError("BJS requires at least one treated cell.")
        if w.all():
            raise ValueError("BJS requires at least one untreated cell to fit the FE model.")

        unit_codes_all, unit_index = pd.factorize(units)
        period_codes_all, period_index = pd.factorize(periods)
        n_units = len(unit_index)
        n_periods = len(period_index)
        n_par = n_units + n_periods

        # Which units / periods appear among untreated cells (i.e. have an FE)?
        u0 = unit_codes_all[~w]
        t0 = period_codes_all[~w]
        unit_seen = np.bincount(u0, minlength=n_units) > 0
        period_seen = np.bincount(t0, minlength=n_periods) > 0

        # Treated cells we can impute: both FEs identified.
        imputable = w & unit_seen[unit_codes_all] & period_seen[period_codes_all]
        n_dropped = int((w & ~imputable).sum())
        if not imputable.any():
            raise ValueError(
                "BJS could not impute counterfactuals for any treated cell "
                "(no overlapping unit/period FEs in the untreated panel). "
                "Check treatment rollout — are there any never-treated cells "
                "for the treated units' periods?"
            )

        # Normal equations of  Y_it = α_i + δ_t + ε_it  on untreated cells,
        # built from counts so we never materialise the dummy matrix.
        #   A = Z₀'Z₀ = [[diag(n_i), N], [N', diag(n_t)]]
        a_mat = np.zeros((n_par, n_par))
        incidence = np.zeros((n_units, n_periods))
        np.add.at(incidence, (u0, t0), 1.0)
        a_mat[:n_units, :n_units] = np.diag(incidence.sum(axis=1))
        a_mat[n_units:, n_units:] = np.diag(incidence.sum(axis=0))
        a_mat[:n_units, n_units:] = incidence
        a_mat[n_units:, :n_units] = incidence.T

        # Right-hand sides: Z₀'y₀ and Z₁'w₁ (w₁ = 1/N₁ on imputable cells).
        n_t = int(imputable.sum())
        u1 = unit_codes_all[imputable]
        t1 = period_codes_all[imputable]
        rhs = np.zeros((n_par, 2))
        rhs[:n_units, 0] = np.bincount(u0, weights=y[~w], minlength=n_units)
        rhs[n_units:, 0] = np.bincount(t0, weights=y[~w], minlength=n_periods)
        rhs[:n_units, 1] = np.bincount(u1, minlength=n_units) / n_t
        rhs[n_units:, 1] = np.bincount(t1, minlength=n_periods) / n_t

        # A is singular (the unit and period dummies share the constant);
        # the minimum-norm solution gives the same fitted values.
        sol, _res, rank, _sv = np.linalg.lstsq(a_mat, rhs, rcond=None)
        n_components = n_par - int(rank)
        if n_components > 1:
            warnings.warn(
                "BJS: the untreated cells split into "
                f"{n_components} disconnected unit/period blocks, so the fixed "
                "effects are not identified across blocks. Imputed outcomes "
                "and SEs may be unreliable.",
                UserWarning,
                stacklevel=2,
            )
        beta = sol[:, 0]
        gamma = sol[:, 1]

        def fitted(coef: np.ndarray, uc: np.ndarray, tc: np.ndarray) -> np.ndarray:
            return np.asarray(coef[uc] + coef[n_units + tc], dtype=float)

        # Step 2: impute Ŷ(0) on treated cells; τ̂_it = Y - Ŷ(0).
        tau_hat = y[imputable] - fitted(beta, u1, t1)
        att = float(tau_hat.mean())

        # Implicit weights v_it: 1/N₁ on imputable treated cells,
        # -z_it'(Z₀'Z₀)⁻Z₁'w₁ on untreated cells, 0 elsewhere.
        v = np.zeros_like(y)
        v[imputable] = 1.0 / n_t
        v[~w] = -fitted(gamma, u0, t0)

        # Residuals ε̃: first-step residuals on untreated cells.
        eps = np.zeros_like(y)
        eps[~w] = y[~w] - fitted(beta, u0, t0)

        # Treated cells: τ̂_it - τ̃_it, τ̃ = cohort × period group average.
        first_treated = pd.Series(periods[w]).groupby(units[w]).min()
        cohort = pd.Series(units[imputable]).map(first_treated).to_numpy()
        group_codes, _ = pd.factorize(pd.MultiIndex.from_arrays([cohort, periods[imputable]]))
        cl_codes_t, _ = pd.factorize(cl_labels[imputable])
        tau_tilde = _group_average(tau_hat, group_codes, cl_codes_t, leave_out=leave_out)
        eps[imputable] = tau_hat - tau_tilde

        cl_codes, cl_index = pd.factorize(cl_labels)
        scores = np.bincount(cl_codes, weights=v * eps, minlength=len(cl_index))
        n_clusters = int((np.bincount(cl_codes, weights=np.abs(v)) > 0).sum())
        se = float(np.sqrt(np.sum(scores**2))) if n_clusters > 1 else float("nan")

        ci, p_value = normal_ci_p(att, se)

        return DidResult(
            method=self.name,
            att=att,
            se=se,
            ci_95=ci,
            p_value=p_value,
            n=int(len(df)),
            diagnostics={
                "n_treated_cells": n_t,
                "n_untreated_cells": int((~w).sum()),
                "n_treated_cells_dropped": n_dropped,
                "n_units": n_units,
                "n_periods": n_periods,
                "method": "imputation (BJS 2024)",
                "cluster": cluster_name,
                "n_clusters": n_clusters,
                "se_method": (
                    "BJS (2024) Thm 3 conservative cluster-robust variance, "
                    + ("leave-out " if leave_out else "")
                    + "cohort x period averages"
                ),
            },
        )


def _group_average(
    values: np.ndarray, groups: np.ndarray, clusters: np.ndarray, *, leave_out: bool
) -> np.ndarray:
    """Average of ``values`` within ``groups``, optionally leaving out own cluster.

    When a group has a single cluster the leave-out average is
    undefined; those cells fall back to the plain group mean.
    """
    n_g = int(groups.max()) + 1
    g_sum = np.bincount(groups, weights=values, minlength=n_g)
    g_cnt = np.bincount(groups, minlength=n_g).astype(float)
    full = g_sum[groups] / g_cnt[groups]
    if not leave_out:
        return np.asarray(full, dtype=float)
    key = groups.astype(np.int64) * (int(clusters.max()) + 1) + clusters
    key_codes, _ = pd.factorize(key)
    gc_sum = np.bincount(key_codes, weights=values)
    gc_cnt = np.bincount(key_codes).astype(float)
    other_cnt = g_cnt[groups] - gc_cnt[key_codes]
    other_sum = g_sum[groups] - gc_sum[key_codes]
    with np.errstate(invalid="ignore", divide="ignore"):
        lo = other_sum / other_cnt
    return np.asarray(np.where(other_cnt > 0, lo, full), dtype=float)
