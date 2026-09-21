"""Orchestrates the AI layer.

Two rules hold everywhere in this module:

1. **Nothing the analyser returns is trusted blindly.** Ids are checked
   against the database, priorities against the workflow enum, and summaries
   against the source text.
2. **Nothing is applied automatically.** Results are stored as insights; a
   human applies them, and the change is recorded as *their* action.
"""

import json
from datetime import datetime

from sqlalchemy.orm import Session

from app.ai.base import Choice
from app.ai.factory import get_analyzer
from app.core.workflow import TicketPriority
from app.models.category import Category
from app.models.department import Department
from app.models.insight import AIInsight
from app.models.ticket import Ticket
from app.models.user import User
from app.repositories.activity_repository import record_change
from app.repositories.comment_repository import get_comments
from app.repositories.ticket_repository import save_ticket


VALID_PRIORITIES = {priority.value for priority in TicketPriority}


class UnknownInsight(Exception):
    """Raised when an insight kind cannot be applied to a ticket."""


def available_choices(db: Session) -> tuple[list[Choice], list[Choice]]:
    categories = [
        Choice(id=row.id, name=row.name, description=row.description)
        for row in db.query(Category).order_by(Category.id.asc()).all()
    ]

    departments = [
        Choice(id=row.id, name=row.name, description=row.description)
        for row in db.query(Department).order_by(Department.id.asc()).all()
    ]

    return categories, departments


def store_insight(
    db: Session,
    ticket_id: int,
    kind: str,
    payload: dict,
    provider: str,
    confidence: float | None = None,
) -> AIInsight:
    insight = AIInsight(
        ticket_id=ticket_id,
        kind=kind,
        payload=json.dumps(payload),
        confidence=confidence,
        provider=provider,
    )

    db.add(insight)
    db.commit()
    db.refresh(insight)

    return insight


def classify_ticket(db: Session, ticket: Ticket) -> AIInsight:
    analyzer = get_analyzer()
    categories, departments = available_choices(db)

    result = analyzer.classify(
        ticket.title,
        ticket.description,
        categories,
        departments,
    )

    category_ids = {choice.id for choice in categories}
    department_ids = {choice.id for choice in departments}

    # Re-validate: an id that no longer exists is dropped, not stored.
    payload = {
        "category_id": (
            result.category_id if result.category_id in category_ids else None
        ),
        "department_id": (
            result.department_id
            if result.department_id in department_ids
            else None
        ),
        "priority": (
            result.priority if result.priority in VALID_PRIORITIES else None
        ),
        "reasoning": result.reasoning,
    }

    return store_insight(
        db,
        ticket.id,
        "classification",
        payload,
        analyzer.name,
        result.confidence,
    )


def score_ticket_urgency(db: Session, ticket: Ticket) -> AIInsight:
    analyzer = get_analyzer()

    result = analyzer.score_urgency(ticket.title, ticket.description)

    return store_insight(
        db,
        ticket.id,
        "urgency",
        {
            "score": result.score,
            "priority": (
                result.priority if result.priority in VALID_PRIORITIES else None
            ),
            "signals": result.signals,
        },
        analyzer.name,
    )


def analyse_ticket_sentiment(db: Session, ticket: Ticket) -> AIInsight:
    analyzer = get_analyzer()

    result = analyzer.analyse_sentiment(ticket.title, ticket.description)

    return store_insight(
        db,
        ticket.id,
        "sentiment",
        {
            "label": result.label,
            "score": result.score,
            "signals": result.signals,
        },
        analyzer.name,
    )


def summarise_ticket(db: Session, ticket: Ticket) -> AIInsight:
    analyzer = get_analyzer()

    comments = [comment.body for comment in get_comments(db, ticket.id)]

    result = analyzer.summarise(ticket.title, ticket.description, comments)

    payload = {
        "summary": result.text,
        "extractive": result.extractive,
    }

    if result.extractive:
        # An extractive summary must quote the source; if it somehow does
        # not, say so rather than presenting it as grounded.
        source = " ".join([ticket.description, *comments])
        payload["grounded"] = all(
            sentence.strip() in source
            for sentence in result.text.split(". ")
            if sentence.strip()
        )

    return store_insight(db, ticket.id, "summary", payload, analyzer.name)


def draft_ticket_reply(
    db: Session,
    ticket: Ticket,
    agent_name: str,
) -> AIInsight:
    analyzer = get_analyzer()

    comments = [comment.body for comment in get_comments(db, ticket.id)]

    result = analyzer.draft_reply(
        ticket.title,
        ticket.description,
        comments,
        agent_name,
    )

    return store_insight(
        db,
        ticket.id,
        "reply",
        {
            "draft": result.text,
            "requires_review": result.requires_review,
        },
        analyzer.name,
    )


def apply_insight(
    db: Session,
    insight: AIInsight,
    ticket: Ticket,
    actor: User,
) -> Ticket:
    """Write a classification insight onto the ticket, as the actor's change."""

    if insight.kind != "classification":
        raise UnknownInsight(
            f"Insights of kind '{insight.kind}' are advisory only"
        )

    payload = json.loads(insight.payload)

    for field in ["category_id", "department_id"]:
        value = payload.get(field)

        if value is not None and getattr(ticket, field) is None:
            record_change(
                db, ticket.id, actor.id, field,
                getattr(ticket, field), value,
            )
            setattr(ticket, field, value)

    priority = payload.get("priority")

    if priority in VALID_PRIORITIES and priority != ticket.priority:
        record_change(
            db, ticket.id, actor.id, "priority", ticket.priority, priority
        )
        ticket.priority = priority

    insight.applied_at = datetime.utcnow()
    insight.applied_by = actor.id

    db.add(insight)

    return save_ticket(db, ticket)
