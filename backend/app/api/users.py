from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_roles
from app.core.roles import Role
from app.models.user import User
from app.repositories.user_repository import (
    get_user,
    get_users,
    set_user_role,
)
from app.schemas.auth import UserResponse, UserRoleUpdate


router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


@router.get(
    "",
    response_model=list[UserResponse],
)
def list_all_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    return get_users(db)


@router.get(
    "/assignable",
    response_model=list[UserResponse],
)
def list_assignable_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.MANAGER, Role.ADMIN)
    ),
):
    """Users a ticket may be assigned to.

    Managers can assign but are not administrators, so they cannot use the
    full user list. This returns only the accounts that are valid assignees
    under the same rule the assign endpoint enforces.
    """

    return [
        user
        for user in get_users(db)
        if user.role in {Role.AGENT.value, Role.MANAGER.value}
    ]


@router.patch(
    "/{user_id}/role",
    response_model=UserResponse,
)
def update_user_role(
    user_id: int,
    role_update: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    user = get_user(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    if user.id == current_user.id and role_update.role != Role.ADMIN.value:
        # Prevents an admin locking the system out of its last administrator.
        raise HTTPException(
            status_code=422,
            detail="You cannot remove your own admin role",
        )

    return set_user_role(db, user, role_update.role)
