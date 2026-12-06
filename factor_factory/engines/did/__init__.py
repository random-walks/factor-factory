"""Difference-in-differences engines + ``estimate()`` dispatcher."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pandas as pd

from ...tidy.panel import Panel
from .._registry import EngineRegistry
from ._base import DidEngine, DidResult

_engines: dict[str, DidEngine] = {}

# TwfeEngine pulls in linearmodels — register lazily so the default
# install (no `[did]` extra) stays importable.
try:
    from .twfe import TwfeEngine

    _engines["twfe"] = TwfeEngine()
except ImportError:  # pragma: no cover - exercised in environments lacking `linearmodels`
    pass

# CallawaySantannaEngine pulls in `differences` (which itself pulls statsmodels).
# Lazy-register so default install stays small.
try:
    from .callaway_santanna import CallawaySantannaEngine

    _engines["cs"] = CallawaySantannaEngine()
except ImportError:  # pragma: no cover
    pass

# Sun-Abraham (2021) also via `differences` with event-study aggregation.
try:
    from .sun_abraham import SunAbrahamEngine

    _engines["sa"] = SunAbrahamEngine()
except ImportError:  # pragma: no cover
    pass

# Borusyak-Jaravel-Spiess (2024) imputation-based — numpy only, always available.
from .borusyak_jaravel_spiess import BorusyakJaravelSpiessEngine  # noqa: E402

_engines["bjs"] = BorusyakJaravelSpiessEngine()

registry: EngineRegistry[DidEngine] = EngineRegistry(_engines)


class DidResults:
    """A small wrapper around a list of ``DidResult`` for side-by-side comparison."""

    def __init__(self, results: list[DidResult]) -> None:
        self.results = results

    def __iter__(self) -> Iterable[DidResult]:
        return iter(self.results)

    def __len__(self) -> int:
        return len(self.results)

    def __getitem__(self, key: int | str) -> DidResult:
        if isinstance(key, int):
            return self.results[key]
        for r in self.results:
            if r.method == key:
                return r
        raise KeyError(
            f"No DidResult with method='{key}' (have: {[r.method for r in self.results]})."
        )

    def summary_table(self) -> pd.DataFrame:
        """Side-by-side comparison: rows = method, columns = stats."""
        rows = []
        for r in self.results:
            rows.append(
                {
                    "method": r.method,
                    "att": r.att,
                    "se": r.se,
                    "ci_lo": r.ci_95[0],
                    "ci_hi": r.ci_95[1],
                    "p_value": r.p_value,
                    "n": r.n,
                }
            )
        return pd.DataFrame(rows).set_index("method")

    def to_records(self) -> list[dict[str, Any]]:
        return [r.to_dict() for r in self.results]


def estimate(
    panel: Panel,
    *,
    methods: tuple[str, ...] = ("twfe",),
    outcome: str | None = None,
    treatment: str = "treatment",
    cluster: str | None = None,
    **engine_specific_kwargs: Any,
) -> DidResults:
    """Estimate the DiD effect under one or more methods.

    Methods are registry keys: ``"twfe"`` (two-way fixed effects),
    ``"cs"`` (Callaway-Sant'Anna), ``"sa"`` (Sun-Abraham) and ``"bjs"``
    (Borusyak-Jaravel-Spiess). TWFE, CS and SA need the
    ``factor-factory[did]`` extra; BJS needs only numpy.

    ``cluster`` names a column (or the ``"unit_id"`` / ``"period"``
    index level) to cluster standard errors on. Every DiD engine honours
    it as of 1.1.0:

    - ``twfe``: one-way clustered SEs from ``linearmodels`` on that
      column. ``cluster=None`` gives heteroskedasticity-robust SEs.
    - ``bjs``: the BJS (2024) conservative cluster-robust variance.
      ``cluster=None`` clusters by unit.
    - ``cs`` / ``sa``: ``None`` or ``"unit_id"`` uses the upstream
      unit-level influence-function SE; any other column sums the
      influence function within clusters (units must nest in clusters).

    Versions before 1.1.0 silently ignored ``cluster`` for ``cs``,
    ``sa`` and ``bjs``, and clustered ``twfe`` by unit whatever column
    was named.
    """
    outcome = outcome or panel.outcome_col
    if not methods:
        raise ValueError("methods must be a non-empty tuple, e.g. ('twfe',).")
    results: list[DidResult] = []
    for m in methods:
        engine = registry[m]
        results.append(
            engine.fit(
                panel,
                outcome=outcome,
                treatment=treatment,
                cluster=cluster,
                **engine_specific_kwargs,
            )
        )
    return DidResults(results)


__all__ = ["DidEngine", "DidResult", "DidResults", "estimate", "registry"]
