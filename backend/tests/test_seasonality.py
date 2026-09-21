"""Day-of-week seasonality and week-over-week movement."""

from datetime import date, timedelta

import pytest

from app.analytics.seasonality import (
    deseasonalise,
    seasonal_anomaly,
    week_start,
    weekday_factors,
    weekly_change,
    weekly_totals,
)


def build_series(
    weeks: int,
    weekday_value: float,
    weekend_value: float,
    end: date,
) -> dict[date, float]:
    """A clean weekly cycle ending on ``end`` (inclusive)."""

    series: dict[date, float] = {}

    for offset in range(weeks * 7):
        day = end - timedelta(days=offset)

        series[day] = (
            weekday_value if day.weekday() < 5 else weekend_value
        )

    return series


@pytest.fixture
def monday():
    # A fixed Monday keeps these tests independent of the day they run.
    return date(2026, 8, 24)


# --- Factor estimation ---------------------------------------------------


def test_factors_detect_a_weekly_cycle(monday):
    series = build_series(6, weekday_value=10, weekend_value=2, end=monday)

    seasonality = weekday_factors(series)

    assert seasonality.detected is True

    # Weekdays sit above the overall median, weekends well below.
    for weekday in range(5):
        assert seasonality.factors[weekday] > seasonality.factors[5]

    assert seasonality.factors[6] < 1.0


def test_flat_traffic_reports_no_seasonality(monday):
    series = build_series(6, weekday_value=8, weekend_value=8, end=monday)

    seasonality = weekday_factors(series)

    assert seasonality.detected is False
    assert seasonality.strength == pytest.approx(0.0, abs=0.01)


def test_factors_are_clamped_against_absurd_values(monday):
    series = build_series(4, weekday_value=1000, weekend_value=0, end=monday)

    seasonality = weekday_factors(series)

    for factor in seasonality.factors.values():
        assert 0.1 <= factor <= 5.0


def test_sparse_weekdays_fall_back_to_no_adjustment():
    # Only three days of history: no weekday has enough observations.
    series = {
        date(2026, 8, 24): 5,
        date(2026, 8, 25): 6,
        date(2026, 8, 26): 4,
    }

    seasonality = weekday_factors(series)

    assert all(factor == 1.0 for factor in seasonality.factors.values())


def test_empty_series_is_handled():
    seasonality = weekday_factors({})

    assert seasonality.detected is False
    assert seasonality.factors == {}


def test_deseasonalising_flattens_the_cycle(monday):
    series = build_series(6, weekday_value=10, weekend_value=2, end=monday)

    adjusted = deseasonalise(series, weekday_factors(series))

    values = list(adjusted.values())

    # After adjustment weekdays and weekends should sit close together.
    assert max(values) - min(values) < (10 - 2)


def test_seasonality_describes_itself(monday):
    series = build_series(6, weekday_value=12, weekend_value=2, end=monday)

    summary = weekday_factors(series).describe()

    assert "x the typical day" in summary


# --- The flaw this work fixes -------------------------------------------


def test_a_normal_quiet_weekend_is_not_an_anomaly():
    """The bug: a pooled baseline made every Sunday look like a collapse."""

    sunday = date(2026, 8, 23)

    series = build_series(6, weekday_value=12, weekend_value=2, end=sunday)

    anomaly, seasonality = seasonal_anomaly("Volume", series, sunday)

    assert seasonality.detected is True
    assert anomaly is None


def test_a_normal_busy_monday_is_not_an_anomaly(monday):
    series = build_series(6, weekday_value=12, weekend_value=2, end=monday)

    anomaly, _ = seasonal_anomaly("Volume", series, monday)

    assert anomaly is None


def test_a_dead_weekday_is_still_caught(monday):
    series = build_series(6, weekday_value=12, weekend_value=2, end=monday)

    # Monday should be busy; zero tickets is a real signal.
    series[monday] = 0

    anomaly, _ = seasonal_anomaly("Volume", series, monday)

    assert anomaly is not None
    assert anomaly.direction == "down"


def test_a_weekend_spike_is_caught_despite_low_expectations():
    """A quiet-day surge would be hidden by a pooled weekday baseline."""

    sunday = date(2026, 8, 23)

    series = build_series(6, weekday_value=12, weekend_value=2, end=sunday)

    series[sunday] = 25

    anomaly, _ = seasonal_anomaly("Volume", series, sunday)

    assert anomaly is not None
    assert anomaly.direction == "up"
    # Measured against a Sunday expectation of ~2, not the pooled median.
    assert anomaly.baseline < 6


def test_the_day_under_test_cannot_inflate_its_own_baseline(monday):
    series = build_series(6, weekday_value=10, weekend_value=2, end=monday)

    series[monday] = 60

    anomaly, _ = seasonal_anomaly("Volume", series, monday)

    assert anomaly is not None
    # If the spike had contaminated the baseline, the expectation would
    # have drifted upward and the change would look smaller.
    assert anomaly.baseline == pytest.approx(10, abs=2)


def test_short_history_reports_nothing(monday):
    series = {monday - timedelta(days=n): 5 for n in range(4)}

    anomaly, _ = seasonal_anomaly("Volume", series, monday)

    assert anomaly is None


def test_missing_target_day_reports_nothing(monday):
    series = build_series(4, 10, 2, end=monday - timedelta(days=1))

    anomaly, _ = seasonal_anomaly("Volume", series, monday)

    assert anomaly is None


def test_all_zero_history_reports_nothing(monday):
    series = {monday - timedelta(days=n): 0 for n in range(28)}

    anomaly, _ = seasonal_anomaly("Volume", series, monday)

    assert anomaly is None


# --- Weekly comparisons --------------------------------------------------


def test_week_start_is_the_preceding_monday():
    assert week_start(date(2026, 8, 26)) == date(2026, 8, 24)
    assert week_start(date(2026, 8, 24)) == date(2026, 8, 24)
    assert week_start(date(2026, 8, 30)) == date(2026, 8, 24)


def test_partial_weeks_are_compared_like_for_like():
    """A Tuesday must not be compared against full seven-day weeks."""

    tuesday = date(2026, 8, 25)

    series = {}

    for offset in range(35):
        series[tuesday - timedelta(days=offset)] = 10

    totals = weekly_totals(series, tuesday, weeks=3)

    # Two elapsed days this week, so prior weeks are truncated to two days.
    assert all(days == 2 for _, _, days in totals)
    assert all(total == 20 for _, total, _ in totals)


def test_weekly_change_reports_a_real_rise():
    tuesday = date(2026, 8, 25)

    series = {}

    for offset in range(35):
        day = tuesday - timedelta(days=offset)
        series[day] = 10

    # This week's two days run much hotter.
    series[tuesday] = 20
    series[date(2026, 8, 24)] = 18

    change = weekly_change("Payments requests", series, tuesday)

    assert change.current == 38
    assert change.previous_typical == 20
    assert change.change_percent == pytest.approx(90.0)
    assert change.significant is True
    assert "increased" in change.describe()


def test_weekly_change_reports_the_headline_sentence():
    """The example this feature exists to produce."""

    sunday = date(2026, 8, 30)

    series = {}

    # Four prior weeks at 100 tickets each.
    for offset in range(7, 35):
        series[sunday - timedelta(days=offset)] = 100 / 7

    # This week 38% higher.
    for offset in range(7):
        series[sunday - timedelta(days=offset)] = 138 / 7

    change = weekly_change("Payment-related requests", series, sunday)

    assert change.change_percent == pytest.approx(38.0, abs=1.0)
    assert "increased 38%" in change.describe()


def test_a_quiet_week_is_reported_as_a_decrease():
    tuesday = date(2026, 8, 25)

    series = {tuesday - timedelta(days=offset): 10 for offset in range(35)}

    series[tuesday] = 1
    series[date(2026, 8, 24)] = 1

    change = weekly_change("Volume", series, tuesday)

    assert change.change_percent < 0
    assert "decreased" in change.describe()


def test_stable_traffic_is_not_significant():
    tuesday = date(2026, 8, 25)

    series = {}

    for offset in range(35):
        day = tuesday - timedelta(days=offset)
        series[day] = 10 + (offset % 3)

    change = weekly_change("Volume", series, tuesday)

    assert change.significant is False


def test_no_prior_history_is_reported_honestly():
    tuesday = date(2026, 8, 25)

    series = {tuesday: 5}

    change = weekly_change("Volume", series, tuesday, weeks=2)

    assert change.change_percent is None
    assert change.significant is False
    assert "no comparable history" in change.describe()
