from sqlalchemy.orm import Session

from app.models.comment import TicketComment


def create_comment(
    db: Session,
    ticket_id: int,
    author_id: int | None,
    body: str,
) -> TicketComment:
    comment = TicketComment(
        ticket_id=ticket_id,
        author_id=author_id,
        body=body,
    )

    db.add(comment)
    db.commit()
    db.refresh(comment)

    return comment


def get_comments(
    db: Session,
    ticket_id: int,
) -> list[TicketComment]:
    return (
        db.query(TicketComment)
        .filter(TicketComment.ticket_id == ticket_id)
        .order_by(TicketComment.created_at.asc(), TicketComment.id.asc())
        .all()
    )
