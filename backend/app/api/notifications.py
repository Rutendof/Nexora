from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.repositories.notification_repository import (
    count_unread,
    get_notification,
    get_notifications,
    mark_all_read,
    mark_read,
)
from app.schemas.automation import NotificationResponse, UnreadCount


router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
)


@router.get(
    "",
    response_model=list[NotificationResponse],
)
def list_my_notifications(
    unread_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_notifications(db, current_user.id, unread_only)


@router.get(
    "/unread-count",
    response_model=UnreadCount,
)
def get_unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return UnreadCount(unread=count_unread(db, current_user.id))


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
)
def read_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notification = get_notification(db, notification_id)

    # Someone else's notification is invisible, not forbidden.
    if notification is None or notification.user_id != current_user.id:
        raise HTTPException(
            status_code=404,
            detail="Notification not found",
        )

    return mark_read(db, notification)


@router.post(
    "/read-all",
    response_model=UnreadCount,
)
def read_all_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    mark_all_read(db, current_user.id)

    return UnreadCount(unread=0)
