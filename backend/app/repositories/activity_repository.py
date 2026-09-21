from sqlalchemy.orm import Session

from app.models.activity import TicketActivity


def record_change(
    db: Session,
    ticket_id: int,
    actor_id: int | None,
    field: str,
    old_value,
    new_value,
) -> TicketActivity | None:
    """Append one field change. No-ops when the value did not actually change."""

    old_text = _as_text(old_value)
    new_text = _as_text(new_value)

    if old_text == new_text:
        return None

    activity = TicketActivity(
        ticket_id=ticket_id,
        actor_id=actor_id,
        field=field,
        old_value=old_text,
        new_value=new_text,
    )

    db.add(activity)

    return activity


def get_activities(
    db: Session,
    ticket_id: int,
) -> list[TicketActivity]:
    return (
        db.query(TicketActivity)
        .filter(TicketActivity.ticket_id == ticket_id)
        .order_by(TicketActivity.created_at.asc(), TicketActivity.id.asc())
        .all()
    )


def _as_text(value) -> str | None:
    if value is None:
        return None

    return str(value)
