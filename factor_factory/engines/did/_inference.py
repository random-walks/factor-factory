"""Shared inference helpers for the DiD adapters.

Everything here is about turning a ``cluster=`` argument into cluster
codes and turning per-unit influence functions or per-cluster scores
into standard errors. Kept separate from the adapters so every DiD
engine resolves ``cluster=`` the same way.
"""

from __future__ import annotations

from math import erf, sqrt

import numpy as np
import pandas as pd

UNIT_LEVEL = "unit_id"
PERIOD_LEVEL = "period"


def cluster_series(df: pd.DataFrame, cluster: str) -> pd.Series:
    """Return the cluster labels for every row of a panel frame.

    ``cluster`` may name a column of ``df`` or a level of its index
    (``"unit_id"`` / ``"period"``). Raises ``ValueError`` if it is
    neither, or if any label is missing. The returned Series is
    aligned with ``df.index``.
    """
    if cluster in df.columns:
        labels = df[cluster]
    elif cluster in (df.index.names or ()):
        labels = pd.Series(df.index.get_level_values(cluster), index=df.index, name=cluster)
    else:
        raise ValueError(
            f"cluster={cluster!r} is neither a column nor an index level of the panel. "
            f"Columns: {list(df.columns)}; index levels: {list(df.index.names)}."
        )
    if labels.isna().any():
        raise ValueError(f"cluster column {cluster!r} has missing values.")
    return labels


def unit_cluster_codes(df: pd.DataFrame, cluster: str | None) -> tuple[np.ndarray, np.ndarray]:
    """Map each unit to an integer cluster code.

    Returns ``(units, codes)`` where ``units`` is the sorted array of
    unique ``unit_id`` values and ``codes[k]`` is the cluster of
    ``units[k]``. ``cluster=None`` or ``"unit_id"`` gives one cluster
    per unit. Any other cluster must be constant within unit (units
    nest in clusters); otherwise ``ValueError``.
    """
    unit_ids = df.index.get_level_values(UNIT_LEVEL)
    if cluster is None or cluster == UNIT_LEVEL:
        units = np.asarray(sorted(pd.unique(unit_ids)))
        return units, np.arange(len(units))
    labels = cluster_series(df, cluster)
    per_unit = pd.DataFrame({"unit": np.asarray(unit_ids), "cl": labels.to_numpy()})
    n_per_unit = per_unit.groupby("unit", sort=True)["cl"].nunique()
    if (n_per_unit > 1).any():
        bad = list(n_per_unit[n_per_unit > 1].index[:5])
        raise ValueError(
            f"cluster={cluster!r} varies within unit (e.g. units {bad}). "
            "This engine needs units nested in clusters (a time-invariant cluster label)."
        )
    first = per_unit.groupby("unit", sort=True)["cl"].first()
    codes, _ = pd.factorize(first.to_numpy())
    return np.asarray(first.index), np.asarray(codes, dtype=int)


def cluster_se_from_influence(psi: np.ndarray, codes: np.ndarray) -> float:
    """Cluster-robust SE of an estimator with per-unit influence function ``psi``.

    ``psi`` follows the ``differences`` / R ``did`` scaling, where the
    unit-level SE is ``sqrt(mean(psi**2) / n)``. Summing ``psi`` within
    cluster gives ``sqrt(G/(G-1) * sum_g (sum_{i in g} psi_i)**2) / n``.
    The ``G/(G-1)`` factor is the usual small-sample correction; it is
    close to 1 unless there are few clusters.
    """
    psi = np.asarray(psi, dtype=float).ravel()
    n = psi.shape[0]
    if codes.shape[0] != n:
        raise ValueError(
            f"influence function has {n} rows but {codes.shape[0]} unit cluster codes."
        )
    sums = np.bincount(codes, weights=psi)
    g = int(sums.shape[0])
    if g < 2:
        return float("nan")
    return float(np.sqrt(g / (g - 1) * np.sum(sums**2)) / n)


def normal_ci_p(att: float, se: float) -> tuple[tuple[float, float], float]:
    """95% normal-approximation CI and two-sided p-value."""
    if not np.isfinite(se) or se <= 0:
        return (float("nan"), float("nan")), float("nan")
    lo = att - 1.959963984540054 * se
    hi = att + 1.959963984540054 * se
    p = 2.0 * (1.0 - _phi(abs(att / se)))
    return (float(lo), float(hi)), float(p)


def _phi(z: float) -> float:
    """Standard-normal CDF via erf."""
    return 0.5 * (1.0 + erf(z / sqrt(2.0)))
