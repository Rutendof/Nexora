"""SQL aggregations behind Nexora Analytics.

Everything here returns plain Python structures; the statistics live in
``app.analytics.stats`` and the shaping in ``app.services.analytics_service``.
"""

from datetime import date, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Query, Session

from app.core.workflow import ACTIVE_STATUSES
from app.models.category import Category
from app.models.department import Department
from app.models.ticket import Ticket
from app.models.user import User


def daily_counts(
    base_query: Query,
    since: datetime,
    until: datetime,
) -> dict[date, int]:
    """Tickets created per calendar day, zero-filled across the window."""

    rows = (
        base_query.with_entities(
            func.date(Ticket.created_at).label("day"),
            func.count(Ticket.id),
        )
        .filter(Ticket.created_at >= since)
        .filter(Ticket.created_at < until)
        .group_by(func.date(Ticket.created_at))
        .all()
    )

    counts = {_as_date(day): count for day, count in rows}

    return _zero_fill(counts, since.date(), until.date())


def daily_counts_for_category(
    base_query: Query,
    category_id: int,
    since: datetime,
    until: datetime,
) -> dict[date, int]:
    return daily_counts(
        base_query.filter(Ticket.category_id == category_id),
        since,
        until,
    )


def daily_counts_for_department(
    base_query: Query,
    department_id: int,
    since: datetime,
    until: datetime,
) -> dict[date, int]:
    return daily_counts(
        base_query.filter(Ticket.department_id == department_id),
        since,
        until,
    )


def resolution_durations(
    base_query: Query,
    since: datetime | None = None,
) -> list[float]:
    """Minutes from creation to resolution for resolved tickets."""

    query = base_query.with_entities(
        Ticket.created_at, Ticket.resolved_at
    ).filter(Ticket.resolved_at.isnot(None))

    if since is not None:
        query = query.filter(Ticket.resolved_at >= since)

    return [
        (resolved_at - created_at).total_seconds() / 60
        for created_at, resolved_at in query.all()
        if created_at is not None and resolved_at is not None
    ]


def resolution_durations_by_department(
    base_query: Query,
    db: Session,
) -> dict[str, list[float]]:
    rows = (
        base_query.with_entities(
            Ticket.department_id, Ticket.created_at, Ticket.resolved_at
        )
        .filter(Ticket.resolved_at.isnot(None))
        .all()
    )

    names = department_names(db)
    grouped: dict[str, list[float]] = {}

    for department_id, created_at, resolved_at in rows:
        if created_at is None or resolved_at is None:
            continue

        label = names.get(department_id, "Unassigned")

        grouped.setdefault(label, []).append(
            (resolved_at - created_at).total_seconds() / 60
        )

    return grouped


def sla_rows(base_query: Query) -> list[tuple]:
    """(priority, department_id, created_at, resolved_at, status) per ticket."""

    return (
        base_query.with_entities(
            Ticket.priority,
            Ticket.department_id,
            Ticket.created_at,
            Ticket.resolved_at,
            Ticket.status,
        )
        .all()
    )


def workload_by_agent(
    base_query: Query,
    db: Session,
) -> list[dict]:
    """Active ticket count per assignee, including agents carrying none."""

    rows = (
        base_query.with_entities(
            Ticket.assigned_to, func.count(Ticket.id)
        )
        .filter(Ticket.status.in_(ACTIVE_STATUSES))
        .group_by(Ticket.assigned_to)
        .all()
    )

    counts = {user_id: count for user_id, count in rows}

    agents = (
        db.query(User)
        .filter(User.role.in_(["agent", "manager"]))
        .order_by(User.id.asc())
        .all()
    )

    workload = [
        {
            "user_id": agent.id,
            "name": agent.name,
            "role": agent.role,
            "active_tickets": counts.get(agent.id, 0),
        }
        for agent in agents
    ]

    unassigned = counts.get(None, 0)

    if unassigned:
        workload.append(
            {
                "user_id": None,
                "name": "Unassigned",
                "role": "-",
                "active_tickets": unassigned,
            }
        )

    return workload


def category_counts(
    base_query: Query,
    db: Session,
    since: datetime | None = None,
) -> dict[str, int]:
    query = base_query.with_entities(
        Ticket.category_id, func.count(Ticket.id)
    )

    if since is not None:
        query = query.filter(Ticket.created_at >= since)

    names = category_names(db)

    return {
        names.get(category_id, "Uncategorised"): count
        for category_id, count in query.group_by(Ticket.category_id).all()
    }


def ticket_titles(
    base_query: Query,
    since: datetime | None = None,
) -> list[str]:
    query = base_query.with_entities(Ticket.title, Ticket.description)

    if since is not None:
        query = query.filter(Ticket.created_at >= since)

    return [f"{title} {description}" for title, description in query.all()]


def category_names(db: Session) -> dict[int | None, str]:
    return {row.id: row.name for row in db.query(Category).all()}


def department_names(db: Session) -> dict[int | None, str]:
    return {row.id: row.name for row in db.query(Department).all()}


def _as_date(value) -> date:
    """SQLite returns strings from date(); PostgreSQL returns date objects."""

    if isinstance(value, str):
        return datetime.strptime(value, "%Y-%m-%d").date()

    if isinstance(value, datetime):
        return value.date()

    return value


def _zero_fill(
    counts: dict[date, int],
    start: date,
    end: date,
) -> dict[date, int]:
    filled: dict[date, int] = {}
    cursor = start

    while cursor < end:
        filled[cursor] = counts.get(cursor, 0)
        cursor += timedelta(days=1)

    return filled
