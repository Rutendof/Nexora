"""Automatic classification and routing for newly created tickets.

The pipeline mirrors what a human triager does:

    new ticket -> match rule -> category / priority / department
              -> pick least-loaded agent in that department
              -> notify the agent

Every decision is written to the ticket's activity trail with ``actor_id``
left null, which is how the UI distinguishes automation from a person.
"""

from dataclasses import dataclass, field

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.roles import Role
from app.core.workflow import ACTIVE_STATUSES
from app.models.rule import RoutingRule
from app.models.ticket import Ticket
from app.models.user import User
from app.repositories.activity_repository import record_change
from app.repositories.notification_repository import create_notification


def suggest_when_unrouted(db: Session, ticket: Ticket) -> None:
    """Ask the AI layer for a suggestion when no rule matched.

    Failures here must never break ticket creation, so everything is
    swallowed: an unrouted ticket with no suggestion is an acceptable
    outcome, a failed create is not.
    """

    from app.services.ai_service import classify_ticket

    try:
        classify_ticket(db, ticket)
    except Exception:
        db.rollback()


@dataclass
class RoutingOutcome:
    """What automation did to a ticket, for logging and tests."""

    rule: RoutingRule | None = None
    assigned_to: int | None = None
    changes: dict[str, object] = field(default_factory=dict)

    @property
    def matched(self) -> bool:
        return self.rule is not None


def split_keywords(keywords: str) -> list[str]:
    return [
        keyword.strip().lower()
        for keyword in keywords.split(",")
        if keyword.strip()
    ]


def rule_matches(rule: RoutingRule, haystack: str) -> bool:
    return any(
        keyword in haystack for keyword in split_keywords(rule.keywords)
    )


def find_matching_rule(
    db: Session,
    ticket: Ticket,
) -> RoutingRule | None:
    """First active rule, in position order, whose keywords appear in the text."""

    haystack = f"{ticket.title}\n{ticket.description}".lower()

    rules = (
        db.query(RoutingRule)
        .filter(RoutingRule.is_active.is_(True))
        .order_by(RoutingRule.position.asc(), RoutingRule.id.asc())
        .all()
    )

    for rule in rules:
        if rule_matches(rule, haystack):
            return rule

    return None


def find_least_loaded_agent(
    db: Session,
    department_id: int | None,
) -> User | None:
    """The agent in ``department_id`` carrying the fewest active tickets."""

    if department_id is None:
        return None

    active_load = (
        db.query(
            Ticket.assigned_to.label("user_id"),
            func.count(Ticket.id).label("load"),
        )
        .filter(Ticket.status.in_(ACTIVE_STATUSES))
        .filter(Ticket.assigned_to.isnot(None))
        .group_by(Ticket.assigned_to)
        .subquery()
    )

    row = (
        db.query(User)
        .outerjoin(active_load, active_load.c.user_id == User.id)
        .filter(User.role == Role.AGENT.value)
        .filter(User.department_id == department_id)
        .order_by(
            func.coalesce(active_load.c.load, 0).asc(),
            User.id.asc(),
        )
        .first()
    )

    return row


def apply_routing(
    db: Session,
    ticket: Ticket,
) -> RoutingOutcome:
    """Classify, route and assign ``ticket``. Safe to call on every create."""

    outcome = RoutingOutcome()

    rule = find_matching_rule(db, ticket)

    if rule is None:
        # No deterministic rule fits, so fall back to the AI layer. It only
        # records a suggestion - a human decides whether to apply it.
        suggest_when_unrouted(db, ticket)

        return outcome

    outcome.rule = rule

    # Automation never overrides values the requester set deliberately.
    if rule.category_id is not None and ticket.category_id is None:
        record_change(
            db, ticket.id, None, "category_id",
            ticket.category_id, rule.category_id,
        )
        ticket.category_id = rule.category_id
        outcome.changes["category_id"] = rule.category_id

    if rule.department_id is not None and ticket.department_id is None:
        record_change(
            db, ticket.id, None, "department_id",
            ticket.department_id, rule.department_id,
        )
        ticket.department_id = rule.department_id
        outcome.changes["department_id"] = rule.department_id

    if rule.priority is not None and rule.priority != ticket.priority:
        record_change(
            db, ticket.id, None, "priority",
            ticket.priority, rule.priority,
        )
        ticket.priority = rule.priority
        outcome.changes["priority"] = rule.priority

    record_change(db, ticket.id, None, "routed_by", None, rule.name)

    agent = find_least_loaded_agent(db, ticket.department_id)

    if agent is not None and ticket.assigned_to is None:
        record_change(
            db, ticket.id, None, "assigned_to",
            ticket.assigned_to, agent.id,
        )
        ticket.assigned_to = agent.id
        outcome.assigned_to = agent.id
        outcome.changes["assigned_to"] = agent.id

        create_notification(
            db,
            user_id=agent.id,
            ticket_id=ticket.id,
            message=f'You were assigned "{ticket.title}"',
        )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return outcome
