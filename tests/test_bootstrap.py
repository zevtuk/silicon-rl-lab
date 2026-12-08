from statistics import mean

import pytest

from srl.eval.bootstrap import bootstrap_mean_ci


def test_ci_brackets_the_mean() -> None:
    values = [0.0, 0.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.0, 0.0, 1.0]
    lo, hi = bootstrap_mean_ci(values, seed=0)
    assert lo <= mean(values) <= hi
    assert 0.0 <= lo <= hi <= 1.0


def test_ci_is_deterministic() -> None:
    values = [0.1, 0.2, 0.3, 0.4, 0.5]
    assert bootstrap_mean_ci(values, seed=7) == bootstrap_mean_ci(values, seed=7)


def test_single_value_has_zero_width() -> None:
    lo, hi = bootstrap_mean_ci([0.4], seed=0)
    assert lo == hi == 0.4


def test_all_equal_values_are_stable() -> None:
    lo, hi = bootstrap_mean_ci([1.0] * 10, seed=0)
    assert lo == hi == 1.0


def test_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        bootstrap_mean_ci([])
    with pytest.raises(ValueError):
        bootstrap_mean_ci([0.5], alpha=0.0)
    with pytest.raises(ValueError):
        bootstrap_mean_ci([0.5], n_boot=0)
