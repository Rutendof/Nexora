"""Nexora Analytics.

Every metric is computed over the rows the requesting user is allowed to
see, so analytics can never become a visibility side-channel.
"""

from collections import Counter
from datetime import datetime, timedelta
from statistics import mean, median

from sqlalchemy.orm import Session

from app.ai.heuristic import tokenise
from app.analytics.seasonality import (
    Seasonality,
    seasonal_anomaly,
    weekday_factors,
    weekly_change,
)
from app.analytics.stats import (
    Anomaly,
    holt_linear,
    percent_change,
)
from app.core.permissions import visible_tickets
from app.core.workflow import ACTIVE_STATUSES, TicketPriority
from app.models.sla import SLAPolicy
from app.models.user import User
from app.repositories.analytics_repository import (
    category_counts,
    category_names,
    daily_counts,
    daily_counts_for_category,
    daily_counts_for_department,
    department_names,
    resolution_durations,
    resolution_durations_by_department,
    sla_rows,
    ticket_titles,
    workload_by_agent,
)


DEFAULT_WINDOW_DAYS = 30

# Trailing days used as the "normal" baseline when judging today.
BASELINE_DAYS = 28


def _window(days: int) -> tuple[datetime, datetime]:
    until = datetime.utcnow().replace(
        hour=0, minute=0, second=0, microsecond=0
    ) + timedelta(days=1)

    return until - timedelta(days=days), until


def volume_trend(
    db: Session,
    user: User,
    days: int = DEFAULT_WINDOW_DAYS,
) -> dict:
    since, until = _window(days)

    counts = daily_counts(visible_tickets(db, user), since, until)
    series = list(counts.values())

    midpoint = len(series) // 2
    first_half = series[:midpoint]
    second_half = series[midpoint:]

    return {
        "days": days,
        "points": [
            {"date": day.isoformat(), "count": count}
            for day, count in counts.items()
        ],
        "total": sum(series),
        "daily_mean": round(mean(series), 2) if series else 0.0,
        "daily_median": round(median(series), 2) if series else 0.0,
        "trend_percent": percent_change(
            sum(second_half), sum(first_half)
        ),
    }


def resolution_performance(db: Session, user: User) -> dict:
    scope = visible_tickets(db, user)

    durations = resolution_durations(scope)
    by_department = resolution_durations_by_department(
        visible_tickets(db, user), db
    )

    def summarise(values: list[float]) -> dict:
        if not values:
            return {
                "count": 0,
                "median_minutes": None,
                "mean_minutes": None,
                "p90_minutes": None,
            }

        ordered = sorted(values)
        index = min(len(ordered) - 1, int(len(ordered) * 0.9))

        return {
            "count": len(values),
            # Median leads because resolution times are right-skewed: a few
            # long-running tickets drag the mean somewhere unrepresentative.
            "median_minutes": round(median(values), 1),
            "mean_minutes": round(mean(values), 1),
            "p90_minutes": round(ordered[index], 1),
        }

    return {
        "overall": summarise(durations),
        "by_department": {
            name: summarise(values) for name, values in by_department.items()
        },
    }


def sla_performance(db: Session, user: User) -> dict:
    policies = db.query(SLAPolicy).all()

    if not policies:
        return {
            "configured": False,
            "policies": 0,
            "overall": None,
            "by_priority": {},
        }

    # Department-specific policies win over the catch-all for a priority.
    specific = {
        (policy.priority, policy.department_id): policy for policy in policies
    }

    def policy_for(priority: str, department_id: int | None) -> SLAPolicy | None:
        return specific.get((priority, department_id)) or specific.get(
            (priority, None)
        )

    now = datetime.utcnow()

    buckets: dict[str, dict[str, int]] = {}

    for priority, department_id, created_at, resolved_at, status in sla_rows(
        visible_tickets(db, user)
    ):
        policy = policy_for(priority, department_id)

        if policy is None or created_at is None:
            continue

        bucket = buckets.setdefault(
            priority, {"measured": 0, "met": 0, "breached": 0, "at_risk": 0}
        )

        target = timedelta(minutes=policy.resolution_minutes)

        if resolved_at is not None:
            bucket["measured"] += 1

            if resolved_at - created_at <= target:
                bucket["met"] += 1
            else:
                bucket["breached"] += 1
        elif status in ACTIVE_STATUSES:
            # Unresolved and already past target is a breach in progress.
            if now - created_at > target:
                bucket["measured"] += 1
                bucket["breached"] += 1
            elif now - created_at > target * 0.75:
                bucket["at_risk"] += 1

    for bucket in buckets.values():
        bucket["compliance_percent"] = (
            round(bucket["met"] / bucket["measured"] * 100, 1)
            if bucket["measured"]
            else None
        )

    measured = sum(bucket["measured"] for bucket in buckets.values())
    met = sum(bucket["met"] for bucket in buckets.values())

    return {
        "configured": True,
        "policies": len(policies),
        "overall": {
            "measured": measured,
            "met": met,
            "compliance_percent": (
                round(met / measured * 100, 1) if measured else None
            ),
            "at_risk": sum(bucket["at_risk"] for bucket in buckets.values()),
        },
        "by_priority": buckets,
    }


def workload_distribution(db: Session, user: User) -> dict:
    rows = workload_by_agent(visible_tickets(db, user), db)

    loads = [row["active_tickets"] for row in rows if row["user_id"] is not None]

    if not loads:
        return {"agents": rows, "balance": None}

    average = mean(loads)
    spread = max(loads) - min(loads)

    return {
        "agents": sorted(
            rows, key=lambda row: -row["active_tickets"]
        ),
        "balance": {
            "mean_load": round(average, 2),
            "max_load": max(loads),
            "min_load": min(loads),
            "spread": spread,
            # A spread wider than the average load means the queue is
            # meaningfully lopsided, not just unevenly rounded.
            "imbalanced": spread > max(average, 1),
        },
    }


def recurring_issues(
    db: Session,
    user: User,
    days: int = DEFAULT_WINDOW_DAYS,
    limit: int = 10,
) -> dict:
    since, _ = _window(days)

    titles = ticket_titles(visible_tickets(db, user), since)

    counter: Counter[str] = Counter()

    for text in titles:
        # Count each term once per ticket, so one verbose ticket cannot
        # manufacture a "recurring" issue on its own.
        counter.update(set(tokenise(text)))

    themes = [
        {"term": term, "tickets": count}
        for term, count in counter.most_common(limit * 3)
        if count > 1
    ][:limit]

    return {
        "days": days,
        "tickets_examined": len(titles),
        "themes": themes,
        "categories": category_counts(visible_tickets(db, user), db, since),
    }


def _signal_series(
    db: Session,
    user: User,
    since: datetime,
    until: datetime,
) -> list[tuple[str, dict]]:
    """Every series the detector watches, labelled for reporting."""

    signals: list[tuple[str, dict]] = [
        ("Overall ticket volume", daily_counts(visible_tickets(db, user), since, until)),
    ]

    for category_id, name in category_names(db).items():
        signals.append(
            (
                f"{name} requests",
                daily_counts_for_category(
                    visible_tickets(db, user), category_id, since, until
                ),
            )
        )

    for department_id, name in department_names(db).items():
        signals.append(
            (
                f"{name} workload",
                daily_counts_for_department(
                    visible_tickets(db, user), department_id, since, until
                ),
            )
        )

    return signals


def detect_anomalies(
    db: Session,
    user: User,
    days: int = BASELINE_DAYS,
) -> dict:
    """Judge the most recent day against a seasonally adjusted baseline.

    Ticket arrivals follow a weekly cycle, so the comparison is made after
    removing day-of-week effects - otherwise every quiet Sunday reads as a
    collapse and every busy Monday hides in the pooled spread.
    """

    since, until = _window(days + 1)

    target = (until - timedelta(days=1)).date()

    found: list[Anomaly] = []
    seasonality: Seasonality | None = None

    for label, counts in _signal_series(db, user, since, until):
        anomaly, signal_seasonality = seasonal_anomaly(label, counts, target)

        if label == "Overall ticket volume":
            seasonality = signal_seasonality

        if anomaly:
            found.append(anomaly)

    found.sort(key=lambda item: abs(item.z_score), reverse=True)

    return {
        "window_days": days,
        "date": target.isoformat(),
        "seasonality": {
            "detected": seasonality.detected if seasonality else False,
            "strength": seasonality.strength if seasonality else 0.0,
            "summary": (
                seasonality.describe() if seasonality else "Insufficient history"
            ),
            "factors": (
                {str(day): round(value, 2) for day, value in seasonality.factors.items()}
                if seasonality
                else {}
            ),
        },
        "anomalies": [
            {
                "label": item.label,
                "observed": item.observed,
                "baseline": item.baseline,
                "z_score": item.z_score,
                "p_value": item.p_value,
                "change_percent": item.change_percent,
                "direction": item.direction,
                "summary": item.describe(),
            }
            for item in found
        ],
    }


def weekly_movements(
    db: Session,
    user: User,
    weeks: int = 5,
) -> dict:
    """Week-to-date versus the same span in prior weeks, per signal.

    This is what produces statements like "Payment-related requests
    increased 38% this week".
    """

    # Enough history for the current partial week plus the comparison weeks.
    since, until = _window(weeks * 7 + 7)

    reference = (until - timedelta(days=1)).date()

    movements = [
        weekly_change(label, counts, reference, weeks=weeks)
        for label, counts in _signal_series(db, user, since, until)
    ]

    movements.sort(
        key=lambda item: abs(item.change_percent or 0), reverse=True
    )

    return {
        "week_starting": (
            reference - timedelta(days=reference.weekday())
        ).isoformat(),
        "days_elapsed": movements[0].days_elapsed if movements else 0,
        "comparison_weeks": weeks - 1,
        "movements": [
            {
                "label": item.label,
                "current": item.current,
                "previous_typical": item.previous_typical,
                "change_percent": item.change_percent,
                "z_score": item.z_score,
                "significant": item.significant,
                "summary": item.describe(),
            }
            for item in movements
        ],
        "highlights": [
            item.describe() for item in movements if item.significant
        ],
    }


def forecast_volume(
    db: Session,
    user: User,
    history_days: int = DEFAULT_WINDOW_DAYS,
    horizon: int = 7,
) -> dict:
    since, until = _window(history_days)

    counts = daily_counts(visible_tickets(db, user), since, until)
    series = list(counts.values())

    forecast = holt_linear(series, horizon)

    start = until.date()

    return {
        "history_days": history_days,
        "horizon": horizon,
        "method": forecast.method,
        "confidence": forecast.confidence,
        "points": [
            {
                "date": (start + timedelta(days=offset)).isoformat(),
                "expected": value,
            }
            for offset, value in enumerate(forecast.values)
        ],
        "expected_total": round(sum(forecast.values), 1),
    }


def overview(db: Session, user: User) -> dict:
    """Everything the analytics page needs, in one round trip."""

    return {
        "volume": volume_trend(db, user),
        "resolution": resolution_performance(db, user),
        "sla": sla_performance(db, user),
        "workload": workload_distribution(db, user),
        "recurring": recurring_issues(db, user),
        "anomalies": detect_anomalies(db, user),
        "weekly": weekly_movements(db, user),
        "forecast": forecast_volume(db, user),
    }


PRIORITY_ORDER = [priority.value for priority in TicketPriority]
