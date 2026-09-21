"""The AI layer: grounding guarantees, advisory-only behaviour, permissions.

These run against the free heuristic backend, so they are deterministic and
cost nothing.
"""

import json

import pytest

from app.ai.base import Choice
from app.ai.heuristic import HeuristicAnalyzer


@pytest.fixture
def analyzer():
    return HeuristicAnalyzer()


@pytest.fixture
def finance(db_session):
    from app.models.department import Department

    department = Department(name="Finance", description="billing payments refunds")

    db_session.add(department)
    db_session.commit()
    db_session.refresh(department)

    return department


@pytest.fixture
def payments(db_session):
    from app.models.category import Category

    category = Category(name="Payments", description="charge refund invoice billing")

    db_session.add(category)
    db_session.commit()
    db_session.refresh(category)

    return category


# --- Grounding: the analyser cannot invent things -----------------------


def test_summary_only_quotes_the_source(analyzer):
    description = (
        "The payment failed at checkout. "
        "The customer tried three times. "
        "Their card was declined each time. "
        "They are now unable to complete the order."
    )

    summary = analyzer.summarise("Checkout broken", description, [])

    assert summary.extractive is True

    # Every sentence returned must appear verbatim in the input.
    for sentence in summary.text.split(". "):
        assert sentence.strip(". ") in description


def test_summary_invents_nothing_for_short_tickets(analyzer):
    summary = analyzer.summarise("Short", "One sentence only.", [])

    assert summary.text == "One sentence only."


def test_classification_cannot_return_an_unknown_category(analyzer):
    result = analyzer.classify(
        "Refund for double charge",
        "billing issue",
        [Choice(id=7, name="Payments", description="refund charge billing")],
        [Choice(id=3, name="Finance", description="billing")],
    )

    # Only ids that were offered can come back.
    assert result.category_id in (7, None)
    assert result.department_id in (3, None)


def test_classification_with_no_options_returns_nothing(analyzer):
    result = analyzer.classify("Anything", "at all", [], [])

    assert result.category_id is None
    assert result.department_id is None
    assert result.confidence == 0.0


def test_classification_is_deterministic(analyzer):
    categories = [
        Choice(id=1, name="Payments", description="refund charge"),
        Choice(id=2, name="Access", description="password login"),
    ]

    first = analyzer.classify("Refund please", "charge issue", categories, [])
    second = analyzer.classify("Refund please", "charge issue", categories, [])

    assert first == second


def test_reply_draft_always_requires_review(analyzer):
    draft = analyzer.draft_reply("Issue", "Something broke", [], "Agent Smith")

    assert draft.requires_review is True
    assert "Agent Smith" in draft.text


# --- Urgency and sentiment ----------------------------------------------


def test_urgency_rises_with_impact_words(analyzer):
    calm = analyzer.score_urgency("Question", "How do I change my address?")
    severe = analyzer.score_urgency(
        "Production is down",
        "Urgent: all customers affected, this is an emergency",
    )

    assert calm.score < severe.score
    assert severe.priority == "urgent"
    assert calm.priority == "low"


def test_urgency_reports_which_signals_fired(analyzer):
    result = analyzer.score_urgency("Outage", "The site is down, this is urgent")

    assert "outage" in result.signals
    assert "urgent" in result.signals


@pytest.mark.parametrize(
    "text,expected",
    [
        ("This is unacceptable and terrible", "negative"),
        ("Thanks, that was excellent and helpful", "positive"),
        ("My address changed last week", "neutral"),
    ],
)
def test_sentiment_labels(analyzer, text, expected):
    assert analyzer.analyse_sentiment("Subject", text).label == expected


def test_sentiment_signals_come_from_the_text(analyzer):
    result = analyzer.analyse_sentiment("Bad", "This is terrible and useless")

    for signal in result.signals:
        assert signal in "this is terrible and useless"


# --- Endpoints -----------------------------------------------------------


def test_ai_status_reports_the_free_backend(users, sign_in):
    status = sign_in("manager").get("/ai/status").json()

    assert status["provider"] == "heuristic"
    assert status["costs_money"] is False


def test_analyse_returns_three_insights(users, sign_in, make_ticket, payments, finance):
    ticket = make_ticket(created_by=users["user"].id, title="Refund for double charge")

    insights = sign_in("manager").post(f"/ai/tickets/{ticket.id}/analyse").json()

    kinds = sorted(insight["kind"] for insight in insights)

    assert kinds == ["classification", "sentiment", "urgency"]
    assert all(insight["provider"] == "heuristic" for insight in insights)


def test_insights_do_not_change_the_ticket(users, sign_in, make_ticket, payments, finance):
    ticket = make_ticket(
        created_by=users["user"].id,
        title="Urgent refund for double charge",
    )

    client = sign_in("manager")
    client.post(f"/ai/tickets/{ticket.id}/analyse")

    after = client.get(f"/tickets/{ticket.id}").json()

    # Advisory only: nothing is applied without a human.
    assert after["category_id"] is None
    assert after["department_id"] is None
    assert after["priority"] == "medium"


def test_applying_an_insight_is_recorded_as_the_humans_action(
    users, sign_in, make_ticket, payments, finance
):
    ticket = make_ticket(
        created_by=users["user"].id,
        title="Refund needed for billing charge",
        description="urgent billing refund problem",
    )

    client = sign_in("manager")

    insights = client.post(f"/ai/tickets/{ticket.id}/analyse").json()
    classification = next(i for i in insights if i["kind"] == "classification")

    applied = client.post(f"/ai/insights/{classification['id']}/apply").json()

    assert applied["applied_at"] is not None
    assert applied["applied_by"] == users["manager"].id

    activity = client.get(f"/tickets/{ticket.id}/activity").json()
    ai_changes = [a for a in activity if a["field"] in {"category_id", "priority"}]

    assert ai_changes, "applying a suggestion should be logged"

    # Crucially, the actor is the person who accepted it, not the system.
    assert all(a["actor_id"] == users["manager"].id for a in ai_changes)


def test_an_insight_cannot_be_applied_twice(
    users, sign_in, make_ticket, payments, finance
):
    ticket = make_ticket(
        created_by=users["user"].id,
        title="Refund billing charge",
        description="billing refund",
    )

    client = sign_in("manager")

    insights = client.post(f"/ai/tickets/{ticket.id}/analyse").json()
    classification = next(i for i in insights if i["kind"] == "classification")

    assert client.post(f"/ai/insights/{classification['id']}/apply").status_code == 200
    assert client.post(f"/ai/insights/{classification['id']}/apply").status_code == 409


def test_non_classification_insights_cannot_be_applied(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")

    summary = client.post(f"/ai/tickets/{ticket.id}/summary").json()

    assert client.post(f"/ai/insights/{summary['id']}/apply").status_code == 422


def test_summary_endpoint_marks_grounding(users, sign_in, make_ticket):
    ticket = make_ticket(
        created_by=users["user"].id,
        title="Long ticket",
    )

    insight = sign_in("agent").post(f"/ai/tickets/{ticket.id}/summary").json()

    assert insight["payload"]["extractive"] is True
    assert insight["payload"]["grounded"] is True


def test_suggested_reply_is_flagged_for_review(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    insight = sign_in("agent").post(
        f"/ai/tickets/{ticket.id}/suggest-reply"
    ).json()

    assert insight["payload"]["requires_review"] is True
    assert users["agent"].name in insight["payload"]["draft"]


# --- Permissions ---------------------------------------------------------


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 200), ("manager", 200), ("agent", 200), ("user", 403)],
)
def test_requesters_cannot_run_analysis(role, expected, users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users[role].id)

    client = sign_in(role)

    assert client.post(f"/ai/tickets/{ticket.id}/analyse").status_code == expected


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 404), ("manager", 404), ("agent", 403)],
)
def test_only_managers_and_admins_apply_insights(role, expected, users, sign_in):
    # 404 because the insight does not exist; 403 proves the role gate fires
    # before the lookup.
    assert sign_in(role).post("/ai/insights/999/apply").status_code == expected


def test_ai_endpoints_require_authentication(client):
    assert client.get("/ai/status").status_code == 401
    assert client.post("/ai/tickets/1/analyse").status_code == 401


def test_insights_follow_ticket_visibility(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["admin"].id)

    # An agent may see unassigned tickets, so use one that is assigned away.
    ticket.assigned_to = users["manager"].id

    assert sign_in("user").get(f"/ai/tickets/{ticket.id}/insights").status_code == 404


# --- Unrouted tickets get a suggestion ----------------------------------


def test_unmatched_ticket_gets_an_ai_suggestion(
    users, sign_in, payments, finance, db_session
):
    from app.models.rule import RoutingRule

    db_session.add(
        RoutingRule(name="Unrelated", keywords="printer", position=10)
    )
    db_session.commit()

    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={
            "title": "Refund for a billing charge",
            "description": "I need a refund for an incorrect invoice charge",
        },
    ).json()

    # No rule matched, so nothing was applied to the ticket itself...
    assert ticket["department_id"] is None

    # ...but a suggestion was recorded for a human to review.
    sign_in("user").post("/auth/logout")

    insights = sign_in("manager").get(
        f"/ai/tickets/{ticket['id']}/insights"
    ).json()

    assert any(insight["kind"] == "classification" for insight in insights)


def test_matched_ticket_skips_the_ai_layer(users, sign_in, db_session, finance):
    from app.models.rule import RoutingRule

    db_session.add(
        RoutingRule(
            name="Refunds",
            keywords="refund",
            department_id=finance.id,
            priority="high",
            position=10,
        )
    )
    db_session.commit()

    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={"title": "Refund please", "description": "refund"},
    ).json()

    assert ticket["department_id"] == finance.id

    sign_in("user").post("/auth/logout")

    insights = sign_in("manager").get(
        f"/ai/tickets/{ticket['id']}/insights"
    ).json()

    # The deterministic path handled it; no AI call was made.
    assert insights == []


def test_payload_round_trips_as_json(users, sign_in, make_ticket, db_session):
    from app.models.insight import AIInsight

    ticket = make_ticket(created_by=users["user"].id)

    sign_in("manager").post(f"/ai/tickets/{ticket.id}/analyse")

    stored = db_session.query(AIInsight).all()

    for insight in stored:
        assert isinstance(json.loads(insight.payload), dict)
