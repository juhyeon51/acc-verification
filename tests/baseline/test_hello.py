from runner.hello_binding import clamp_int


def test_value_within_range_is_unchanged():
    assert clamp_int(5, 0, 10) == 5


def test_value_below_lower_bound_returns_lo():
    assert clamp_int(-3, 0, 10) == 0


def test_value_above_upper_bound_returns_hi():
    assert clamp_int(42, 0, 10) == 10
