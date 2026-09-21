import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.factory import get_analyzer
from app.api.auth import get_current_user
from app.api.tickets import load_visible_ticket
from app.core.database import get_db
from app.core.permissions import require_roles
from app.core.roles import Role
from app.models.insight import AIInsight
from app.models.user import User
from app.schemas.ai import (
    AIInsightResponse,
    AIStatus,
)
from app.services.ai_service import (
    UnknownInsight,
    analyse_ticket_sentiment,
    apply_insight,
    classify_ticket,
    draft_ticket_reply,
    score_ticket_urgency,
    summarise_ticket,
)


router = APIRouter(
    prefix="/ai",
    tags=["AI"],
)


def to_response(insight: AIInsight) -> AIInsightResponse:
    return AIInsightResponse(
        id=insight.id,
        ticket_id=insight.ticket_id,
        kind=insight.kind,
        payload=json.loads(insight.payload),
        confidence=insight.confidence,
        provider=insight.provider,
        applied_at=insight.applied_at,
        applied_by=insight.applied_by,
        created_at=insight.created_at,
    )


@router.get(
    "/status",
    response_model=AIStatus,
)
def ai_status(
    current_user: User = Depends(get_current_user),
):
    """Which backend is active, so the UI can label AI output honestly."""

    analyzer = get_analyzer()

    return AIStatus(
        provider=analyzer.name,
        costs_money=analyzer.name != "heuristic",
    )


@router.get(
    "/tickets/{ticket_id}/insights",
    response_model=list[AIInsightResponse],
)
def list_insights(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    insights = (
        db.query(AIInsight)
        .filter(AIInsight.ticket_id == ticket.id)
        .order_by(AIInsight.created_at.desc(), AIInsight.id.desc())
        .all()
    )

    return [to_response(insight) for insight in insights]


@router.post(
    "/tickets/{ticket_id}/analyse",
    response_model=list[AIInsightResponse],
)
def analyse_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.AGENT, Role.MANAGER, Role.ADMIN)
    ),
):
    """Classification, urgency and sentiment in one pass."""

    ticket = load_visible_ticket(ticket_id, db, current_user)

    return [
        to_response(classify_ticket(db, ticket)),
        to_response(score_ticket_urgency(db, ticket)),
        to_response(analyse_ticket_sentiment(db, ticket)),
    ]


@router.post(
    "/tickets/{ticket_id}/summary",
    response_model=AIInsightResponse,
)
def summarise(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.AGENT, Role.MANAGER, Role.ADMIN)
    ),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    return to_response(summarise_ticket(db, ticket))


@router.post(
    "/tickets/{ticket_id}/suggest-reply",
    response_model=AIInsightResponse,
)
def suggest_reply(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.AGENT, Role.MANAGER, Role.ADMIN)
    ),
):
    ticket = load_visible_ticket(ticket_id, db, current_user)

    return to_response(draft_ticket_reply(db, ticket, current_user.name))


@router.post(
    "/insights/{insight_id}/apply",
    response_model=AIInsightResponse,
)
def apply(
    insight_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.MANAGER, Role.ADMIN)
    ),
):
    """A human accepts a suggestion. The change is logged as their action."""

    insight = (
        db.query(AIInsight).filter(AIInsight.id == insight_id).first()
    )

    if insight is None:
        raise HTTPException(
            status_code=404,
            detail="Insight not found",
        )

    ticket = load_visible_ticket(insight.ticket_id, db, current_user)

    if insight.applied_at is not None:
        raise HTTPException(
            status_code=409,
            detail="This suggestion has already been applied",
        )

    try:
        apply_insight(db, insight, ticket, current_user)
    except UnknownInsight as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    db.refresh(insight)

    return to_response(insight)
