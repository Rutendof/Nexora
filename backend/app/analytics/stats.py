"""Statistical primitives for Nexora Analytics.

Pure standard library. Every function here is deterministic and unit-tested,
so an anomaly the dashboard reports can be reproduced and defended.

Design notes:

* Baselines use the **median and MAD**, not mean and standard deviation. A
  single large spike inflates a standard deviation enough to hide itself;
  the median absolute deviation is unaffected by up to half the points.
* Count data is additionally checked against a **Poisson** expectation,
  which is the right model for arrivals-per-day and stops small-number
  noise ("2 tickets became 3") being reported as a 50% surge.
* Forecasting uses **Holt's linear method** - level plus trend exponential
  smoothing - which needs no dependencies and degrades sensibly on short
  series.
"""

import math
from dataclasses import dataclass
from statistics import median


# Scale factor making MAD a consistent estimator of sigma for normal data.
MAD_TO_SIGMA = 1.4826

# |z| beyond this is a candidate anomaly. Deliberately stricter than the
# textbook 3.0 because daily ticket counts are noisy and false alarms are
# expensive to an operations team.
DEFAULT_Z_THRESHOLD = 3.5

# Poisson tail probability below which a count is judged genuinely unusual.
DEFAULT_P_THRESHOLD = 0.01


@dataclass
class Anomaly:
    label: str
    observed: float
    baseline: float
    z_score: float
    p_value: float
    change_ratio: float | None
    direction: str

    @property
    def change_percent(self) -> float | None:
        if self.change_ratio is None:
            return None

        return round(self.change_ratio * 100, 1)

    def describe(self) -> str:
        """A sentence an operations lead can act on."""

        if self.change_percent is None:
            return (
                f"{self.label}: {self.observed:.0f} versus a typical "
                f"{self.baseline:.0f}"
            )

        movement = "increased" if self.direction == "up" else "decreased"

        return (
            f"{self.label} {movement} {abs(self.change_percent):.0f}% "
            f"({self.observed:.0f} versus a typical {self.baseline:.0f})"
        )


def mad(values: list[float]) -> float:
    """Median absolute deviation."""

    if not values:
        return 0.0

    centre = median(values)

    return median([abs(value - centre) for value in values])


def robust_scale(values: list[float]) -> float:
    """MAD rescaled to be comparable with a standard deviation."""

    return mad(values) * MAD_TO_SIGMA


def robust_z(value: float, baseline: list[float]) -> float:
    """How many robust standard deviations ``value`` sits from the baseline.

    Returns 0.0 when the baseline has no spread at all, rather than dividing
    by zero - a flat history cannot tell us anything about surprise.
    """

    if not baseline:
        return 0.0

    scale = robust_scale(baseline)

    if scale == 0:
        return 0.0

    return (value - median(baseline)) / scale


def anscombe(value: float) -> float:
    """Variance-stabilising transform for count data.

    2*sqrt(x + 3/8) maps a Poisson variable to one that is approximately
    normal with unit variance. Differences on this scale are therefore
    directly comparable to z-scores, and - unlike a plain sqrt(lambda)
    approximation - it stays accurate in the low tail, where a count of
    zero against an expectation of twelve genuinely is extraordinary.
    """

    return 2.0 * math.sqrt(max(0.0, value) + 0.375)


def stabilised_z(observed: float, expected: float) -> float:
    """Anscombe-transformed difference, usable as a z-score for counts."""

    return anscombe(observed) - anscombe(expected)


def poisson_sf(observed: int, expected: float) -> float:
    """P(X >= observed) for X ~ Poisson(expected).

    Computed with lgamma so large counts do not overflow.
    """

    if expected <= 0:
        return 0.0 if observed > 0 else 1.0

    if observed <= 0:
        return 1.0

    # Sum the lower tail then complement; the upper tail needs unbounded terms.
    cumulative = 0.0

    for k in range(observed):
        log_pmf = -expected + k * math.log(expected) - math.lgamma(k + 1)
        cumulative += math.exp(log_pmf)

    return max(0.0, min(1.0, 1.0 - cumulative))


def poisson_cdf(observed: int, expected: float) -> float:
    """P(X <= observed) for X ~ Poisson(expected)."""

    if expected <= 0:
        return 1.0

    cumulative = 0.0

    for k in range(observed + 1):
        log_pmf = -expected + k * math.log(expected) - math.lgamma(k + 1)
        cumulative += math.exp(log_pmf)

    return max(0.0, min(1.0, cumulative))


def detect_anomaly(
    label: str,
    observed: float,
    baseline: list[float],
    z_threshold: float = DEFAULT_Z_THRESHOLD,
    p_threshold: float = DEFAULT_P_THRESHOLD,
    count_data: bool = True,
    min_baseline: int = 7,
) -> Anomaly | None:
    """Flag ``observed`` only when it is both large *and* statistically odd.

    Requiring agreement between a robust z-score and a Poisson tail test is
    what keeps small-count noise out of the report.
    """

    if len(baseline) < min_baseline:
        return None

    centre = median(baseline)
    scale = robust_scale(baseline)

    if scale == 0:
        # A perfectly flat history has no observed spread, but counts still
        # carry an intrinsic one. The Anscombe transform supplies it without
        # the low-tail inaccuracy of a plain sqrt(lambda) approximation.
        # An all-zero baseline is excluded - it establishes no rate to be
        # surprised about, and would otherwise flag the first ticket in
        # every unused category.
        if not count_data or centre <= 0:
            return None

        z = stabilised_z(observed, centre)
    else:
        z = (observed - centre) / scale

    if abs(z) < z_threshold:
        return None

    if count_data:
        if observed >= centre:
            p_value = poisson_sf(int(round(observed)), max(centre, 0.5))
        else:
            p_value = poisson_cdf(int(round(observed)), max(centre, 0.5))

        if p_value > p_threshold:
            return None
    else:
        p_value = 0.0

    change_ratio = (
        (observed - centre) / centre if centre > 0 else None
    )

    return Anomaly(
        label=label,
        observed=observed,
        baseline=centre,
        z_score=round(z, 2),
        p_value=round(p_value, 6),
        change_ratio=change_ratio,
        direction="up" if observed >= centre else "down",
    )


@dataclass
class Forecast:
    values: list[float]
    method: str
    confidence: str


def holt_linear(
    series: list[float],
    horizon: int,
    alpha: float = 0.5,
    beta: float = 0.3,
) -> Forecast:
    """Level-plus-trend exponential smoothing.

    Falls back to simpler methods on short series rather than producing a
    confident-looking projection from three data points.
    """

    if horizon <= 0:
        return Forecast(values=[], method="none", confidence="none")

    if not series:
        return Forecast(
            values=[0.0] * horizon,
            method="no-data",
            confidence="none",
        )

    if len(series) < 4:
        # Too short for a trend; repeat the mean.
        average = sum(series) / len(series)

        return Forecast(
            values=[round(average, 2)] * horizon,
            method="mean",
            confidence="low",
        )

    level = series[0]
    trend = series[1] - series[0]

    for value in series[1:]:
        previous_level = level
        level = alpha * value + (1 - alpha) * (level + trend)
        trend = beta * (level - previous_level) + (1 - beta) * trend

    values = [
        # Ticket counts cannot be negative, so the projection is floored.
        round(max(0.0, level + step * trend), 2)
        for step in range(1, horizon + 1)
    ]

    confidence = "medium" if len(series) >= 14 else "low"

    return Forecast(values=values, method="holt-linear", confidence=confidence)


def percent_change(current: float, previous: float) -> float | None:
    if previous == 0:
        return None

    return round((current - previous) / previous * 100, 1)
