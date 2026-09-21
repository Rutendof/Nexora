from enum import Enum


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class TicketPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


# Legal edges of the ticket lifecycle. Anything absent here is rejected.
ALLOWED_TRANSITIONS: dict[TicketStatus, frozenset[TicketStatus]] = {
    TicketStatus.OPEN: frozenset(
        {TicketStatus.IN_PROGRESS, TicketStatus.CANCELLED}
    ),
    TicketStatus.IN_PROGRESS: frozenset(
        {TicketStatus.RESOLVED, TicketStatus.OPEN, TicketStatus.CANCELLED}
    ),
    TicketStatus.RESOLVED: frozenset(
        {TicketStatus.CLOSED, TicketStatus.OPEN}
    ),
    TicketStatus.CLOSED: frozenset(),
    TicketStatus.CANCELLED: frozenset(),
}


# Statuses that still represent outstanding work.
ACTIVE_STATUSES = (
    TicketStatus.OPEN.value,
    TicketStatus.IN_PROGRESS.value,
)


def can_transition(
    current: str,
    target: str,
) -> bool:
    try:
        source = TicketStatus(current)
        destination = TicketStatus(target)
    except ValueError:
        return False

    return destination in ALLOWED_TRANSITIONS[source]


def allowed_next(current: str) -> list[str]:
    try:
        source = TicketStatus(current)
    except ValueError:
        return []

    return sorted(status.value for status in ALLOWED_TRANSITIONS[source])
