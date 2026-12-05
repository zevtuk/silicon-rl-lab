"""Unbiased pass@k estimator.

Reference: Chen et al., "Evaluating Large Language Models Trained on Code" (2021).
"""

from __future__ import annotations

from math import comb


def pass_at_k(n: int, c: int, k: int) -> float:
    """Probability that at least one of k samples solves the task.

    n: total samples drawn for the task
    c: number of correct samples
    k: samples considered at evaluation time

    Uses the unbiased estimator 1 - C(n-c, k) / C(n, k).
    """
    if n < 0 or c < 0 or c > n:
        raise ValueError(f"invalid counts: n={n}, c={c}")
    if k <= 0:
        raise ValueError(f"k must be >= 1, got {k}")
    if c == 0:
        return 0.0
    if n - c < k:
        return 1.0
    return 1.0 - comb(n - c, k) / comb(n, k)
