from runner.hello_binding import clamp_int


def test_value_within_range_is_unchanged():
    result = clamp_int(5, 0, 10)
    assert result == 5


def test_value_below_lower_bound_returns_lo():
    result = clamp_int(-3, 0, 10)
    assert result == 0


def test_value_above_upper_bound_returns_hi():
    result = clamp_int(42, 0, 10)
    assert result == 10
