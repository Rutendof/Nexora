from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Query, Session

from app.core.workflow import (
    ACTIVE_STATUSES,
    TicketPriority,
    TicketStatus,
)
from app.models.ticket import Ticket


def count_by_column(
    db: Session,
    base_query: Query,
    column,
    known_values: list[str],
) -> dict[str, int]:
    """Group counts for one column, zero-filled across ``known_values``."""

    rows = (
        base_query.with_entities(column, func.count(Ticket.id))
        .group_by(column)
        .all()
    )

    counts = {value: 0 for value in known_values}

    for value, count in rows:
        if value in counts:
            counts[value] = count

    return counts


def count_by_status(db: Session, base_query: Query) -> dict[str, int]:
    return count_by_column(
        db,
        base_query,
        Ticket.status,
        [status.value for status in TicketStatus],
    )


def count_by_priority(db: Session, base_query: Query) -> dict[str, int]:
    return count_by_column(
        db,
        base_query,
        Ticket.priority,
        [priority.value for priority in TicketPriority],
    )


def count_total(base_query: Query) -> int:
    return base_query.count()


def count_overdue(base_query: Query, now: datetime) -> int:
    return (
        base_query.filter(Ticket.due_date.isnot(None))
        .filter(Ticket.due_date < now)
        .filter(Ticket.status.in_(ACTIVE_STATUSES))
        .count()
    )


def count_unassigned(base_query: Query) -> int:
    return (
        base_query.filter(Ticket.assigned_to.is_(None))
        .filter(Ticket.status.in_(ACTIVE_STATUSES))
        .count()
    )


def resolution_durations(base_query: Query) -> list[float]:
    """Seconds from creation to resolution, for every resolved ticket."""

    rows = (
        base_query.with_entities(Ticket.created_at, Ticket.resolved_at)
        .filter(Ticket.resolved_at.isnot(None))
        .all()
    )

    return [
        (resolved_at - created_at).total_seconds()
        for created_at, resolved_at in rows
        if resolved_at is not None and created_at is not None
    ]
