from srl.eval.passk import pass_at_k


def test_bounds() -> None:
    assert pass_at_k(10, 0, 1) == 0.0
    assert pass_at_k(10, 10, 1) == 1.0
    assert pass_at_k(10, 5, 10) == 1.0


def test_single_sample_matches_ratio() -> None:
    assert abs(pass_at_k(10, 3, 1) - 0.3) < 1e-12


def test_known_value() -> None:
    # 1 - C(2, 2) / C(4, 2) = 1 - 1/6
    assert abs(pass_at_k(4, 2, 2) - 5 / 6) < 1e-12


def test_invalid() -> None:
    for args in [(0, 1, 1), (10, -1, 1), (10, 1, 0)]:
        try:
            pass_at_k(*args)
        except ValueError:
            continue
        raise AssertionError(f"expected ValueError for {args}")
