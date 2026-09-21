from datetime import datetime

from sqlalchemy.orm import Session

from app.models.notification import Notification


def create_notification(
    db: Session,
    user_id: int,
    message: str,
    ticket_id: int | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        ticket_id=ticket_id,
        message=message,
    )

    db.add(notification)

    return notification


def get_notifications(
    db: Session,
    user_id: int,
    unread_only: bool = False,
) -> list[Notification]:
    query = db.query(Notification).filter(Notification.user_id == user_id)

    if unread_only:
        query = query.filter(Notification.read_at.is_(None))

    return query.order_by(Notification.created_at.desc(), Notification.id.desc()).all()


def get_notification(
    db: Session,
    notification_id: int,
) -> Notification | None:
    return (
        db.query(Notification)
        .filter(Notification.id == notification_id)
        .first()
    )


def count_unread(
    db: Session,
    user_id: int,
) -> int:
    return (
        db.query(Notification)
        .filter(Notification.user_id == user_id)
        .filter(Notification.read_at.is_(None))
        .count()
    )


def mark_read(
    db: Session,
    notification: Notification,
) -> Notification:
    if notification.read_at is None:
        notification.read_at = datetime.utcnow()

        db.add(notification)
        db.commit()
        db.refresh(notification)

    return notification


def mark_all_read(
    db: Session,
    user_id: int,
) -> int:
    now = datetime.utcnow()

    updated = (
        db.query(Notification)
        .filter(Notification.user_id == user_id)
        .filter(Notification.read_at.is_(None))
        .update({Notification.read_at: now}, synchronize_session=False)
    )

    db.commit()

    return updated
