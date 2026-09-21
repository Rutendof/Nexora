from datetime import datetime

from sqlalchemy import or_
from sqlalchemy.orm import Query, Session

from app.models.ticket import Ticket
from app.schemas.ticket import TicketCreate


SORTABLE_FIELDS = {
    "created_at": Ticket.created_at,
    "updated_at": Ticket.updated_at,
    "due_date": Ticket.due_date,
    "priority": Ticket.priority,
    "status": Ticket.status,
}



def create_ticket(
    db: Session,
    ticket_data: TicketCreate,
    created_by: int | None = None,
) -> Ticket:
    ticket = Ticket(
        title=ticket_data.title,
        description=ticket_data.description,
        department_id=ticket_data.department_id,
        category_id=ticket_data.category_id,
        due_date=ticket_data.due_date,
        created_by=created_by,
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return ticket


def filter_tickets(
    query: Query,
    search: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    department_id: int | None = None,
    category_id: int | None = None,
    assigned_to: int | None = None,
    unassigned: bool | None = None,
    created_by: int | None = None,
    due_before: datetime | None = None,
) -> Query:
    if search:
        pattern = f"%{search}%"

        query = query.filter(
            or_(
                Ticket.title.ilike(pattern),
                Ticket.description.ilike(pattern),
            )
        )

    if status:
        query = query.filter(Ticket.status == status)

    if priority:
        query = query.filter(Ticket.priority == priority)

    if department_id is not None:
        query = query.filter(Ticket.department_id == department_id)

    if category_id is not None:
        query = query.filter(Ticket.category_id == category_id)

    if assigned_to is not None:
        query = query.filter(Ticket.assigned_to == assigned_to)

    if unassigned:
        query = query.filter(Ticket.assigned_to.is_(None))

    if created_by is not None:
        query = query.filter(Ticket.created_by == created_by)

    if due_before is not None:
        query = query.filter(Ticket.due_date <= due_before)

    return query


def paginate_tickets(
    query: Query,
    page: int,
    page_size: int,
    sort_by: str = "created_at",
    descending: bool = True,
) -> tuple[list[Ticket], int]:
    total = query.count()

    column = SORTABLE_FIELDS.get(sort_by, Ticket.created_at)
    ordering = column.desc() if descending else column.asc()

    items = (
        query.order_by(ordering, Ticket.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return items, total


def get_tickets(
    db: Session,
    base_query: Query | None = None,
) -> list[Ticket]:
    query = base_query if base_query is not None else db.query(Ticket)

    return query.order_by(Ticket.created_at.desc()).all()


def get_ticket(
    db: Session,
    ticket_id: int,
    base_query: Query | None = None,
) -> Ticket | None:
    query = base_query if base_query is not None else db.query(Ticket)

    return query.filter(Ticket.id == ticket_id).first()


def save_ticket(
    db: Session,
    ticket: Ticket,
) -> Ticket:
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return ticket
