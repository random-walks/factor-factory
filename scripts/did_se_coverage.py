"""Monte Carlo coverage of the DiD engines' 95% CIs against known truth.

Reproduces the 1.1.0 rows of the table in
docs/cookbook/did-standard-errors.md. Needs the [did] extra and joblib.

    uv run python scripts/did_se_coverage.py --reps 1000 --clusters 30
    uv run python scripts/did_se_coverage.py --reps 1000 --iid

The 1.0.3 rows in that table came from running the same draws through
the 1.0.3 engine code.
"""

from __future__ import annotations

import argparse
import warnings
from typing import Any

import numpy as np
from joblib import Parallel, delayed

CASES = (
    ("bjs", "cl", "att_cells"),
    ("bjs", None, "att_cells"),
    ("cs", "cl", "att_cells"),
    ("cs", None, "att_cells"),
    ("sa", "cl", "att_event"),
    ("sa", None, "att_event"),
)
TWFE_CASES = (None, "unit_id", "cl")


def one_draw(seed: int, kw: dict[str, Any]) -> dict[str, tuple[float, float, float]]:
    warnings.filterwarnings("ignore")
    from factor_factory.engines.did import registry
    from factor_factory.tests._fixtures.clustered_did import clustered_staggered_panel

    out: dict[str, tuple[float, float, float]] = {}
    d = clustered_staggered_panel(seed, **kw)
    for method, cluster, truth in CASES:
        r = registry[method].fit(d.panel, outcome="outcome", cluster=cluster)
        out[f"{method} cluster={cluster}"] = (r.att, r.se, getattr(d, truth))
    # TWFE is only unbiased with a constant effect.
    h = clustered_staggered_panel(seed, heterogeneous=False, **kw)
    for cluster in TWFE_CASES:
        r = registry["twfe"].fit(h.panel, outcome="outcome", cluster=cluster)
        out[f"twfe cluster={cluster}"] = (r.att, r.se, 2.0)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=1000)
    ap.add_argument("--clusters", type=int, default=30)
    ap.add_argument("--iid", action="store_true", help="no cluster shock, no autocorrelation")
    args = ap.parse_args()
    kw: dict[str, Any] = {"n_clusters": args.clusters}
    if args.iid:
        kw.update(cluster_shock_sd=0.0, unit_ar=0.0)

    draws = Parallel(n_jobs=-1)(delayed(one_draw)(1000 + s, kw) for s in range(args.reps))
    print(f"reps={args.reps} {kw}")
    print(f"{'engine / SE':26s} {'bias':>7s} {'sd(att)':>8s} {'mean se':>8s} {'cover95':>8s}")
    for key in draws[0]:
        a = np.array([d[key] for d in draws])
        att, se, truth = a[:, 0], a[:, 1], a[:, 2]
        cover = np.mean(np.abs(att - truth) <= 1.959964 * se)
        print(
            f"{key:26s} {np.mean(att - truth):7.3f} {att.std(ddof=1):8.3f} "
            f"{se.mean():8.3f} {cover:8.3f}"
        )


if __name__ == "__main__":
    main()
