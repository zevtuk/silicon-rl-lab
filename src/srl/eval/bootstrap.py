"""Bootstrap confidence intervals for pass@k over a task suite.

The unit of resampling is the **task**, not the sample. Samples from the same
task share a prompt and a model, so they are not independent draws from the
population we care about. The headline number is a mean over tasks, and the
honest question is: "how much would that mean move if we had drawn a different
suite of ten tasks?"

Resampling tasks answers that question. With ten tasks the interval is wide,
and that width is the point: a 10-task suite cannot pin down a model's ability
to within a few points.
"""

from __future__ import annotations

import random
from statistics import mean


def bootstrap_mean_ci(
    values: list[float],
    *,
    n_boot: int = 2_000,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float]:
    """Percentile bootstrap CI for the mean of ``values``.

    ``values`` are usually per-task pass@k scores in ``[0, 1]``. The seed is
    explicit so a report can be reproduced byte for byte.
    """
    if not values:
        raise ValueError("bootstrap_mean_ci needs at least one value")
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    if n_boot < 1:
        raise ValueError(f"n_boot must be >= 1, got {n_boot}")

    rng = random.Random(seed)
    n = len(values)
    estimates: list[float] = []
    for _ in range(n_boot):
        resample = [values[rng.randrange(n)] for _ in range(n)]
        estimates.append(mean(resample))
    estimates.sort()

    lo_index = max(0, int((alpha / 2.0) * n_boot))
    hi_index = min(n_boot - 1, int((1.0 - alpha / 2.0) * n_boot) - 1)
    return estimates[lo_index], estimates[hi_index]
