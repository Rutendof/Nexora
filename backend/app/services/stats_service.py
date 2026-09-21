from datetime import datetime
from statistics import median

from sqlalchemy.orm import Session

from app.core.permissions import visible_tickets
from app.models.user import User
from app.repositories.stats_repository import (
    count_by_priority,
    count_by_status,
    count_overdue,
    count_total,
    count_unassigned,
    resolution_durations,
)


def build_ticket_stats(
    db: Session,
    user: User,
    now: datetime | None = None,
) -> dict:
    """Aggregate ticket metrics over exactly the rows ``user`` may see."""

    now = now or datetime.utcnow()

    # Each helper re-derives the scoped query: SQLAlchemy Query objects are
    # immutable per filter call, but counting consumes them, so they are not
    # shared between aggregates.
    def scope():
        return visible_tickets(db, user)

    durations = resolution_durations(scope())

    return {
        "total": count_total(scope()),
        "by_status": count_by_status(db, scope()),
        "by_priority": count_by_priority(db, scope()),
        "overdue": count_overdue(scope(), now),
        "unassigned": count_unassigned(scope()),
        "resolved_count": len(durations),
        "median_resolution_seconds": (
            median(durations) if durations else None
        ),
    }
