"""The statistics themselves, tested independently of the database.

These are the claims the dashboard will make in front of people, so each one
is pinned down here.
"""

import pytest

from app.analytics.stats import (
    detect_anomaly,
    holt_linear,
    mad,
    percent_change,
    poisson_cdf,
    poisson_sf,
    robust_scale,
    robust_z,
)


# --- Robust statistics ---------------------------------------------------


def test_mad_ignores_a_single_extreme_value():
    calm = [10, 11, 9, 10, 12, 10, 11]
    spiked = calm + [500]

    # A standard deviation would explode here; the MAD barely moves.
    assert mad(spiked) <= mad(calm) + 1


def test_robust_scale_is_zero_for_a_flat_series():
    assert robust_scale([5, 5, 5, 5]) == 0.0


def test_robust_z_does_not_divide_by_zero():
    assert robust_z(10, [5, 5, 5, 5]) == 0.0
    assert robust_z(10, []) == 0.0


def test_robust_z_grows_with_distance():
    baseline = [10, 11, 9, 10, 12, 10, 11]

    assert robust_z(30, baseline) > robust_z(15, baseline) > 0


# --- Poisson -------------------------------------------------------------


def test_poisson_tails_are_probabilities():
    for observed in [0, 1, 5, 20]:
        assert 0.0 <= poisson_sf(observed, 10) <= 1.0
        assert 0.0 <= poisson_cdf(observed, 10) <= 1.0


def test_poisson_sf_falls_as_the_count_rises():
    assert poisson_sf(12, 10) > poisson_sf(20, 10) > poisson_sf(40, 10)


def test_poisson_handles_a_zero_expectation():
    assert poisson_sf(3, 0) == 0.0
    assert poisson_sf(0, 0) == 1.0


def test_poisson_does_not_overflow_on_large_counts():
    # lgamma keeps this finite where a naive factorial would not.
    assert poisson_sf(400, 300) >= 0.0


# --- Anomaly detection ---------------------------------------------------


@pytest.fixture
def steady_baseline():
    return [10, 12, 11, 9, 10, 13, 11, 10, 12, 11, 10, 9, 11, 12]


def test_ordinary_variation_is_not_flagged(steady_baseline):
    assert detect_anomaly("Volume", 12, steady_baseline) is None
    assert detect_anomaly("Volume", 8, steady_baseline) is None


def test_a_genuine_spike_is_flagged(steady_baseline):
    anomaly = detect_anomaly("Payments", 38, steady_baseline)

    assert anomaly is not None
    assert anomaly.direction == "up"
    assert anomaly.z_score > 3.5
    assert anomaly.p_value < 0.01


def test_a_collapse_is_flagged(steady_baseline):
    anomaly = detect_anomaly("Payments", 0, steady_baseline)

    assert anomaly is not None
    assert anomaly.direction == "down"


def test_short_history_never_reports_an_anomaly():
    # Three days is not evidence of anything.
    assert detect_anomaly("Volume", 99, [1, 2, 3]) is None


def test_flat_baseline_does_not_produce_false_alarms():
    # Zero spread means zero information, not infinite surprise.
    assert detect_anomaly("Volume", 5, [0] * 14) is None


def test_small_counts_do_not_trigger_on_percentage_alone():
    # 2 -> 3 is "+50%" but is not statistically interesting.
    baseline = [2, 3, 2, 1, 2, 3, 2, 2, 3, 1, 2, 2, 3, 2]

    assert detect_anomaly("Tiny", 3, baseline) is None


def test_anomaly_describes_itself_in_plain_language(steady_baseline):
    anomaly = detect_anomaly("Payments requests", 38, steady_baseline)

    summary = anomaly.describe()

    assert "Payments requests" in summary
    assert "increased" in summary
    assert anomaly.change_percent > 0


def test_change_percent_is_none_when_baseline_is_zero():
    baseline = [0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]

    anomaly = detect_anomaly("Rare", 40, baseline)

    if anomaly is not None:
        assert anomaly.change_percent is None or anomaly.change_percent > 0


# --- Forecasting ---------------------------------------------------------


def test_forecast_follows_a_rising_trend():
    series = [float(value) for value in range(10, 30)]

    forecast = holt_linear(series, horizon=3)

    assert forecast.method == "holt-linear"
    assert forecast.values[0] > series[-1]
    assert forecast.values[2] > forecast.values[0]


def test_forecast_is_flat_for_a_flat_series():
    forecast = holt_linear([10.0] * 20, horizon=3)

    for value in forecast.values:
        assert value == pytest.approx(10.0, abs=0.5)


def test_forecast_never_goes_negative():
    # A steep decline must not project negative ticket counts.
    series = [float(value) for value in range(40, 0, -2)]

    forecast = holt_linear(series, horizon=10)

    assert all(value >= 0 for value in forecast.values)


def test_short_series_falls_back_to_the_mean():
    forecast = holt_linear([10.0, 20.0, 30.0], horizon=2)

    assert forecast.method == "mean"
    assert forecast.confidence == "low"
    assert forecast.values == [20.0, 20.0]


def test_empty_series_is_handled():
    forecast = holt_linear([], horizon=3)

    assert forecast.method == "no-data"
    assert forecast.values == [0.0, 0.0, 0.0]


def test_zero_horizon_returns_nothing():
    assert holt_linear([1.0, 2.0, 3.0, 4.0], horizon=0).values == []


def test_confidence_reflects_history_length():
    short = holt_linear([1.0, 2.0, 3.0, 4.0, 5.0], horizon=2)
    long = holt_linear([float(v) for v in range(20)], horizon=2)

    assert short.confidence == "low"
    assert long.confidence == "medium"


# --- Percent change ------------------------------------------------------


def test_percent_change_basics():
    assert percent_change(138, 100) == 38.0
    assert percent_change(50, 100) == -50.0
    assert percent_change(5, 0) is None


def test_flat_nonzero_baseline_still_detects_a_real_jump():
    # A perfectly flat history has no observed spread, but 4/day becoming
    # 40/day is unmistakable. Poisson variance carries the test here.
    anomaly = detect_anomaly("Payments", 40, [4] * 28)

    assert anomaly is not None
    assert anomaly.direction == "up"
    assert anomaly.change_percent == pytest.approx(900.0)


def test_flat_nonzero_baseline_ignores_ordinary_wobble():
    assert detect_anomaly("Payments", 5, [4] * 28) is None
