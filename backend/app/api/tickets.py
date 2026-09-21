from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.core.permissions import can_change_status, require_roles
from app.core.roles import Role
from app.core.workflow import allowed_next
from app.models.ticket import Ticket
from app.models.user import User
from app.repositories.activity_repository import get_activities
from app.repositories.comment_repository import (
    create_comment,
    get_comments,
)
from app.repositories.department_repository import get_department
from app.repositories.user_repository import get_user
from app.schemas.ticket import (
    ActivityResponse,
    CommentCreate,
    CommentResponse,
    Page,
    TicketAssign,
    TicketCreate,
    TicketDetailsUpdate,
    TicketPriorityUpdate,
    TicketResponse,
    TicketStatusUpdate,
)
from app.services.ticket_service import (
    TransitionNotAllowed,
    assign_ticket,
    create_new_ticket,
    find_ticket,
    search_tickets,
    set_ticket_priority,
    set_ticket_status,
    update_ticket_details,
)


router = APIRouter(
    prefix="/tickets",
    tags=["Tickets"],
)


def load_visible_ticket(
    ticket_id: int,
    db: Session,
    user: User,
) -> Ticket:
    ticket = find_ticket(db, ticket_id, user)

    if ticket is None:
        # Hidden rows 404 rather than 403, so ticket existence stays private.
        raise HTTPException(
            status_code=404,
            detail="Ticket not found",
        )

    return ticket


def require_department_exists(
    db: Session,
    department_id: int | None,
) -> None:
    if department_id is None:
        return

    if get_department(db, department_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found",
        )


@router.post(
    "",
    response_model=TicketResponse,
    status_code=201,
)
def create_ticket(
    ticket_data: TicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_department_exists(db, ticket_data.department_id)

    return create_new_ticket(db, ticket_data, current_user.id)


@router.get(
    "",
    response_model=Page[TicketResponse],
)
def get_all_tickets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    search: str | None = Query(default=None, max_length=255),
    status: str | None = None,
    priority: str | None = None,
    department_id: int | None = None,
    assigned_to: int | None = None,
    unassigned: bool = False,
    created_by: int | None = None,
    due_before: datetime | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    sort_by: str = Query(default="created_at"),
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
):
    items, total = search_tickets(
        db,
        current_user,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        descending=order == "desc",
        search=search,
        status=status,
        priority=priority,
        department_id=department_id,
        assigned_to=assigned_to,
        unassigned=unassigned,
        created_by=created_by,
        due_before=due_before,
    )

    return Page[TicketResponse](
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.get(
    "/{ticket_id}",
    response_model=TicketResponse,
)
def get_single_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return load_visible_ticket(ticket_id, db, current_user)


@router.get(
    "/{ticket_id}/transitions",
    response_model=list[str],
)
def get_allowed_transitions(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    if not can_change_status(current_user, ticket):
        return []

    return allowed_next(ticket.status)


@router.patch(
    "/{ticket_id}/assign",
    response_model=TicketResponse,
)
def assign(
    ticket_id: int,
    assignment: TicketAssign,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.MANAGER, Role.ADMIN)
    ),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    if assignment.assigned_to is not None:
        assignee = get_user(db, assignment.assigned_to)

        if assignee is None:
            raise HTTPException(
                status_code=404,
                detail="Assignee not found",
            )

        if assignee.role not in {Role.AGENT.value, Role.MANAGER.value}:
            raise HTTPException(
                status_code=422,
                detail="Tickets can only be assigned to agents or managers",
            )

    return assign_ticket(db, ticket, assignment.assigned_to, current_user)


@router.patch(
    "/{ticket_id}/priority",
    response_model=TicketResponse,
)
def update_priority(
    ticket_id: int,
    priority_update: TicketPriorityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.MANAGER, Role.ADMIN)
    ),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    return set_ticket_priority(
        db, ticket, priority_update.priority, current_user
    )


@router.patch(
    "/{ticket_id}/status",
    response_model=TicketResponse,
)
def update_status(
    ticket_id: int,
    status_update: TicketStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    if not can_change_status(current_user, ticket):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to change the status",
        )

    try:
        return set_ticket_status(
            db, ticket, status_update.status, current_user
        )
    except TransitionNotAllowed as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error


@router.patch(
    "/{ticket_id}",
    response_model=TicketResponse,
)
def update_details(
    ticket_id: int,
    details: TicketDetailsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.MANAGER, Role.ADMIN)
    ),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    fields_set = details.model_fields_set

    if "department_id" in fields_set:
        require_department_exists(db, details.department_id)

    return update_ticket_details(
        db,
        ticket,
        current_user,
        department_id=details.department_id,
        due_date=details.due_date,
        update_department="department_id" in fields_set,
        update_due_date="due_date" in fields_set,
    )


@router.get(
    "/{ticket_id}/comments",
    response_model=list[CommentResponse],
)
def list_comments(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    return get_comments(db, ticket.id)


@router.post(
    "/{ticket_id}/comments",
    response_model=CommentResponse,
    status_code=201,
)
def add_comment(
    ticket_id: int,
    comment: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    return create_comment(db, ticket.id, current_user.id, comment.body)


@router.get(
    "/{ticket_id}/activity",
    response_model=list[ActivityResponse],
)
def list_activity(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    return get_activities(db, ticket.id)
