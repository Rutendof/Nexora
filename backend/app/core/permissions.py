from fastapi import Depends, HTTPException
from sqlalchemy.orm import Query, Session

from app.api.auth import get_current_user
from app.core.roles import FULL_VISIBILITY_ROLES, Role
from app.models.ticket import Ticket
from app.models.user import User


def require_roles(*allowed_roles: Role):
    """Dependency factory: rejects users outside ``allowed_roles`` with 403."""

    allowed = {role.value for role in allowed_roles}

    def dependency(
        current_user: User = Depends(get_current_user),
    ) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to perform this action",
            )

        return current_user

    return dependency


def visible_tickets(
    db: Session,
    user: User,
) -> Query:
    """Base ticket query narrowed to the rows ``user`` is allowed to see."""

    query = db.query(Ticket)

    if user.role in {role.value for role in FULL_VISIBILITY_ROLES}:
        return query

    if user.role == Role.AGENT.value:
        return query.filter(
            (Ticket.assigned_to == user.id)
            | (Ticket.assigned_to.is_(None))
        )

    return query.filter(Ticket.created_by == user.id)


def can_change_status(
    user: User,
    ticket: Ticket,
) -> bool:
    if user.role in {Role.ADMIN.value, Role.MANAGER.value}:
        return True

    return (
        user.role == Role.AGENT.value
        and ticket.assigned_to == user.id
    )
