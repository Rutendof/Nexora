from datetime import datetime

from sqlalchemy.orm import Session

from app.core.permissions import visible_tickets
from app.core.workflow import TicketStatus, can_transition
from app.models.ticket import Ticket
from app.models.user import User
from app.repositories.activity_repository import record_change
from app.repositories.ticket_repository import (
    create_ticket,
    filter_tickets,
    get_ticket,
    get_tickets,
    paginate_tickets,
    save_ticket,
)
from app.schemas.ticket import TicketCreate
from app.services.routing_service import apply_routing


class TransitionNotAllowed(Exception):
    """Raised when a status change is not a legal edge of the workflow."""

    def __init__(self, current: str, target: str):
        super().__init__(f"Cannot move a ticket from {current} to {target}")

        self.current = current
        self.target = target


def create_new_ticket(
    db: Session,
    ticket_data: TicketCreate,
    created_by: int | None = None,
) -> Ticket:
    ticket = create_ticket(db, ticket_data, created_by)

    record_change(db, ticket.id, created_by, "status", None, ticket.status)
    db.commit()

    # Classification, routing and assignment happen inline on create.
    apply_routing(db, ticket)

    return ticket


def search_tickets(
    db: Session,
    user: User,
    page: int = 1,
    page_size: int = 25,
    sort_by: str = "created_at",
    descending: bool = True,
    **filters,
) -> tuple[list[Ticket], int]:
    query = filter_tickets(visible_tickets(db, user), **filters)

    return paginate_tickets(query, page, page_size, sort_by, descending)


def list_tickets(
    db: Session,
    user: User,
) -> list[Ticket]:
    return get_tickets(db, visible_tickets(db, user))


def find_ticket(
    db: Session,
    ticket_id: int,
    user: User,
) -> Ticket | None:
    return get_ticket(db, ticket_id, visible_tickets(db, user))


def assign_ticket(
    db: Session,
    ticket: Ticket,
    assignee_id: int | None,
    actor: User,
) -> Ticket:
    record_change(
        db, ticket.id, actor.id, "assigned_to",
        ticket.assigned_to, assignee_id,
    )

    ticket.assigned_to = assignee_id

    return save_ticket(db, ticket)


def set_ticket_priority(
    db: Session,
    ticket: Ticket,
    priority: str,
    actor: User,
) -> Ticket:
    record_change(
        db, ticket.id, actor.id, "priority",
        ticket.priority, priority,
    )

    ticket.priority = priority

    return save_ticket(db, ticket)


def set_ticket_status(
    db: Session,
    ticket: Ticket,
    status: str,
    actor: User,
) -> Ticket:
    if not can_transition(ticket.status, status):
        raise TransitionNotAllowed(ticket.status, status)

    record_change(
        db, ticket.id, actor.id, "status",
        ticket.status, status,
    )

    ticket.status = status

    # Lifecycle stamps are derived from the transition, never client-supplied.
    if status == TicketStatus.RESOLVED.value:
        ticket.resolved_at = datetime.utcnow()

    if status == TicketStatus.CLOSED.value:
        ticket.closed_at = datetime.utcnow()

    if status == TicketStatus.OPEN.value:
        ticket.resolved_at = None
        ticket.closed_at = None

    return save_ticket(db, ticket)


def update_ticket_details(
    db: Session,
    ticket: Ticket,
    actor: User,
    department_id: int | None = None,
    due_date: datetime | None = None,
    update_department: bool = False,
    update_due_date: bool = False,
) -> Ticket:
    if update_department:
        record_change(
            db, ticket.id, actor.id, "department_id",
            ticket.department_id, department_id,
        )

        ticket.department_id = department_id

    if update_due_date:
        record_change(
            db, ticket.id, actor.id, "due_date",
            ticket.due_date, due_date,
        )

        ticket.due_date = due_date

    return save_ticket(db, ticket)
