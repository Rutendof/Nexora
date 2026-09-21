"""Day-of-week seasonality and weekly comparisons.

Operational ticket volume is strongly weekly: weekdays run several times
busier than weekends. Comparing a Sunday against a baseline that pools
weekdays and weekends produces two failures at once - quiet weekends look
like outages, and genuinely busy Mondays hide inside the pooled spread.

The fix here is **ratio-to-median deseasonalisation**:

1. Estimate a multiplicative factor per weekday (that weekday's median
   divided by the overall median).
2. Divide each observation by its weekday's factor, putting every day on a
   common footing.
3. Run the robust detector on the deseasonalised series, but keep the
   Poisson gate on the *raw* count against a re-seasonalised expectation,
   so the count model stays valid.

This keeps the full history as baseline - 28 days stays 28 points, rather
than the 4 points a "same weekday only" baseline would leave.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median

from app.analytics.stats import (
    DEFAULT_P_THRESHOLD,
    DEFAULT_Z_THRESHOLD,
    Anomaly,
    poisson_cdf,
    poisson_sf,
    robust_scale,
    stabilised_z,
)


# Factors outside this range are treated as unreliable and clamped. A
# weekday cannot plausibly be 20x the median; that is a data problem.
MIN_FACTOR = 0.1
MAX_FACTOR = 5.0

# Weekdays need at least this many observations before their factor is
# trusted; below it the factor falls back to 1.0 (no adjustment).
MIN_OBSERVATIONS_PER_WEEKDAY = 2

# Statistical significance alone is not enough to be worth reporting; a
# movement must also clear this effect size.
MIN_REPORTABLE_CHANGE_PERCENT = 15.0


@dataclass
class Seasonality:
    factors: dict[int, float]
    strength: float

    @property
    def detected(self) -> bool:
        """Whether the weekly pattern is strong enough to be worth correcting."""

        return self.strength >= 0.25

    def factor_for(self, day: date) -> float:
        return self.factors.get(day.weekday(), 1.0)

    def describe(self) -> str:
        if not self.detected:
            return "No material day-of-week pattern"

        busiest = max(self.factors, key=lambda key: self.factors[key])
        quietest = min(self.factors, key=lambda key: self.factors[key])

        return (
            f"{WEEKDAY_NAMES[busiest]} runs "
            f"{self.factors[busiest]:.1f}x the typical day, "
            f"{WEEKDAY_NAMES[quietest]} {self.factors[quietest]:.1f}x"
        )


WEEKDAY_NAMES = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


def weekday_factors(series: dict[date, float]) -> Seasonality:
    """Multiplicative day-of-week factors, relative to the overall median."""

    if not series:
        return Seasonality(factors={}, strength=0.0)

    overall = median(list(series.values()))

    if overall <= 0:
        # Nothing to normalise against; treat every day as equivalent.
        return Seasonality(
            factors={day: 1.0 for day in range(7)}, strength=0.0
        )

    grouped: dict[int, list[float]] = {}

    for day, value in series.items():
        grouped.setdefault(day.weekday(), []).append(value)

    factors: dict[int, float] = {}

    for weekday in range(7):
        values = grouped.get(weekday, [])

        if len(values) < MIN_OBSERVATIONS_PER_WEEKDAY:
            factors[weekday] = 1.0
            continue

        factor = median(values) / overall

        factors[weekday] = min(MAX_FACTOR, max(MIN_FACTOR, factor))

    observed = [
        factors[weekday]
        for weekday in range(7)
        if len(grouped.get(weekday, [])) >= MIN_OBSERVATIONS_PER_WEEKDAY
    ]

    if len(observed) < 2:
        strength = 0.0
    else:
        # Spread of the factors: 0 means every day behaves identically.
        strength = round(max(observed) - min(observed), 3)

    return Seasonality(factors=factors, strength=strength)


def deseasonalise(
    series: dict[date, float],
    seasonality: Seasonality,
) -> dict[date, float]:
    return {
        day: value / seasonality.factor_for(day)
        for day, value in series.items()
    }


def seasonal_anomaly(
    label: str,
    history: dict[date, float],
    target: date,
    z_threshold: float = DEFAULT_Z_THRESHOLD,
    p_threshold: float = DEFAULT_P_THRESHOLD,
    min_baseline: int = 7,
) -> tuple[Anomaly | None, Seasonality]:
    """Judge ``target`` against a seasonally adjusted baseline."""

    if target not in history:
        return None, Seasonality(factors={}, strength=0.0)

    # Factors and baseline both exclude the day under test, so a spike can
    # never inflate the very expectation it is being measured against.
    baseline_series = {
        day: value for day, value in history.items() if day != target
    }

    if len(baseline_series) < min_baseline:
        return None, Seasonality(factors={}, strength=0.0)

    seasonality = weekday_factors(baseline_series)

    factor = seasonality.factor_for(target)

    adjusted = deseasonalise(baseline_series, seasonality)
    adjusted_values = list(adjusted.values())

    observed_raw = history[target]
    observed_adjusted = observed_raw / factor

    centre_adjusted = median(adjusted_values)
    scale = robust_scale(adjusted_values)

    if scale == 0:
        # No observed spread: fall back to the count model's own variance.
        if centre_adjusted <= 0:
            return None, seasonality

        z = stabilised_z(observed_adjusted, centre_adjusted)
    else:
        z = (observed_adjusted - centre_adjusted) / scale

    if abs(z) < z_threshold:
        return None, seasonality

    # Re-seasonalise the expectation so the Poisson test compares raw counts
    # against what this particular weekday should produce.
    expected_raw = centre_adjusted * factor

    if observed_raw >= expected_raw:
        p_value = poisson_sf(int(round(observed_raw)), max(expected_raw, 0.5))
    else:
        p_value = poisson_cdf(int(round(observed_raw)), max(expected_raw, 0.5))

    if p_value > p_threshold:
        return None, seasonality

    change_ratio = (
        (observed_raw - expected_raw) / expected_raw
        if expected_raw > 0
        else None
    )

    return (
        Anomaly(
            label=label,
            observed=observed_raw,
            baseline=round(expected_raw, 2),
            z_score=round(z, 2),
            p_value=round(p_value, 6),
            change_ratio=change_ratio,
            direction="up" if observed_raw >= expected_raw else "down",
        ),
        seasonality,
    )


# --- Weekly comparisons --------------------------------------------------


@dataclass
class WeeklyChange:
    label: str
    current: int
    previous_typical: float
    change_percent: float | None
    z_score: float | None
    days_elapsed: int
    significant: bool

    def describe(self) -> str:
        if self.change_percent is None:
            return (
                f"{self.label}: {self.current} this week "
                f"(no comparable history)"
            )

        movement = "increased" if self.change_percent >= 0 else "decreased"

        return (
            f"{self.label} {movement} {abs(self.change_percent):.0f}% "
            f"this week ({self.current} versus a typical "
            f"{self.previous_typical:.0f})"
        )


def week_start(day: date) -> date:
    """The Monday on or before ``day``."""

    return day - timedelta(days=day.weekday())


def weekly_totals(
    series: dict[date, float],
    reference: date,
    weeks: int = 5,
) -> list[tuple[date, float, int]]:
    """(week_start, total, days_counted) for the current and prior weeks.

    Prior weeks are truncated to the same number of elapsed days as the
    current week, so a Tuesday is never compared against full seven-day
    weeks - the single most common way week-over-week numbers mislead.
    """

    current_start = week_start(reference)
    days_elapsed = (reference - current_start).days + 1

    results: list[tuple[date, float, int]] = []

    for offset in range(weeks):
        start = current_start - timedelta(weeks=offset)

        total = sum(
            value
            for day, value in series.items()
            if start <= day < start + timedelta(days=days_elapsed)
        )

        results.append((start, total, days_elapsed))

    return results


def weekly_change(
    label: str,
    series: dict[date, float],
    reference: date,
    weeks: int = 5,
    z_threshold: float = 2.0,
    min_change_percent: float = MIN_REPORTABLE_CHANGE_PERCENT,
) -> WeeklyChange:
    """Compare this week-to-date against the same span in prior weeks.

    A movement is reported only when it is both statistically unlikely and
    large enough to act on. Prior weeks that happen to cluster tightly can
    make a 6% drift "significant" at z=2; nobody needs telling about it.
    """

    totals = weekly_totals(series, reference, weeks)

    current = totals[0][1]
    priors = [total for _, total, _ in totals[1:]]
    days_elapsed = totals[0][2]

    if not priors:
        return WeeklyChange(
            label=label,
            current=int(current),
            previous_typical=0.0,
            change_percent=None,
            z_score=None,
            days_elapsed=days_elapsed,
            significant=False,
        )

    typical = median(priors)

    change_percent = (
        round((current - typical) / typical * 100, 1) if typical > 0 else None
    )

    scale = robust_scale(priors)

    if scale == 0 and typical > 0:
        scale = math.sqrt(typical)

    z = round((current - typical) / scale, 2) if scale > 0 else None

    return WeeklyChange(
        label=label,
        current=int(current),
        previous_typical=round(typical, 1),
        change_percent=change_percent,
        z_score=z,
        days_elapsed=days_elapsed,
        significant=bool(
            z is not None
            and abs(z) >= z_threshold
            and change_percent is not None
            and abs(change_percent) >= min_change_percent
        ),
    )
