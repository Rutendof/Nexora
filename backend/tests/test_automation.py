"""Workflow automation: classification, routing, assignment, notification."""

import pytest


@pytest.fixture
def finance(db_session):
    from app.models.department import Department

    department = Department(name="Finance", description="Money matters")

    db_session.add(department)
    db_session.commit()
    db_session.refresh(department)

    return department


@pytest.fixture
def payments(db_session):
    from app.models.category import Category

    category = Category(name="Payments")

    db_session.add(category)
    db_session.commit()
    db_session.refresh(category)

    return category


@pytest.fixture
def make_rule(db_session):
    def _make_rule(
        name="Payments rule",
        keywords="charged twice,double charge,refund",
        category_id=None,
        department_id=None,
        priority="high",
        position=100,
        is_active=True,
    ):
        from app.models.rule import RoutingRule

        rule = RoutingRule(
            name=name,
            keywords=keywords,
            category_id=category_id,
            department_id=department_id,
            priority=priority,
            position=position,
            is_active=is_active,
        )

        db_session.add(rule)
        db_session.commit()
        db_session.refresh(rule)

        return rule

    return _make_rule


@pytest.fixture
def finance_agent(db_session, users, finance):
    """The role-fixture agent, moved into Finance."""

    agent = users["agent"]
    agent.department_id = finance.id

    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    return agent


# --- The headline scenario ----------------------------------------------


def test_charged_twice_is_classified_routed_and_assigned(
    users, sign_in, make_rule, finance, payments, finance_agent
):
    make_rule(category_id=payments.id, department_id=finance.id, priority="high")

    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={
            "title": "Customer has been charged twice",
            "description": "The card was debited two times for one order.",
        },
    ).json()

    assert ticket["category_id"] == payments.id
    assert ticket["department_id"] == finance.id
    assert ticket["priority"] == "high"
    assert ticket["assigned_to"] == finance_agent.id


def test_routing_decisions_appear_in_the_activity_trail(
    users, sign_in, make_rule, finance, payments, finance_agent
):
    make_rule(
        name="Payments to Finance",
        category_id=payments.id,
        department_id=finance.id,
        priority="high",
    )

    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={"title": "Charged twice again", "description": "duplicate debit"},
    ).json()

    activity = client.get(f"/tickets/{ticket['id']}/activity").json()
    by_field = {a["field"]: a for a in activity}

    assert by_field["routed_by"]["new_value"] == "Payments to Finance"
    assert by_field["priority"]["new_value"] == "high"
    assert by_field["department_id"]["new_value"] == str(finance.id)

    # Automation is recorded as a null actor, which is how the UI tells
    # "the system did this" from "a person did this".
    assert by_field["routed_by"]["actor_id"] is None
    assert by_field["priority"]["actor_id"] is None


def test_assigned_agent_is_notified(
    users, sign_in, make_rule, finance, finance_agent
):
    make_rule(department_id=finance.id)

    sign_in("user").post(
        "/tickets",
        json={"title": "Charged twice", "description": "d"},
    )

    sign_in("user").post("/auth/logout")

    notifications = sign_in("agent").get("/notifications").json()

    assert len(notifications) == 1
    assert "Charged twice" in notifications[0]["message"]
    assert notifications[0]["read_at"] is None


# --- Matching behaviour --------------------------------------------------


def test_no_match_leaves_the_ticket_untouched(users, sign_in, make_rule, finance):
    make_rule(department_id=finance.id, keywords="refund")

    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={"title": "Laptop is broken", "description": "screen cracked"},
    ).json()

    assert ticket["department_id"] is None
    assert ticket["category_id"] is None
    assert ticket["priority"] == "medium"
    assert ticket["assigned_to"] is None


def test_matching_is_case_insensitive_and_searches_description(
    users, sign_in, make_rule, finance
):
    make_rule(department_id=finance.id, keywords="double charge")

    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={
            "title": "Billing problem",
            "description": "There was a DOUBLE CHARGE on the invoice.",
        },
    ).json()

    assert ticket["department_id"] == finance.id


def test_first_rule_by_position_wins(users, sign_in, make_rule, finance, payments):
    make_rule(
        name="Specific",
        keywords="charged twice",
        priority="urgent",
        position=10,
    )
    make_rule(
        name="General",
        keywords="charged",
        priority="low",
        position=20,
    )

    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={"title": "Customer charged twice", "description": "d"},
    ).json()

    assert ticket["priority"] == "urgent"


def test_inactive_rules_are_skipped(users, sign_in, make_rule):
    make_rule(priority="urgent", is_active=False)

    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={"title": "Charged twice", "description": "d"},
    ).json()

    assert ticket["priority"] == "medium"


def test_automation_does_not_override_explicit_choices(
    users, sign_in, make_rule, finance, payments, db_session
):
    from app.models.department import Department

    other = Department(name="Engineering")
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)

    make_rule(category_id=payments.id, department_id=finance.id)

    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={
            "title": "Charged twice",
            "description": "d",
            "department_id": other.id,
        },
    ).json()

    # The requester picked a department; the rule must not silently move it.
    assert ticket["department_id"] == other.id


# --- Least-loaded assignment --------------------------------------------


def test_assignment_picks_the_least_loaded_agent(
    users, sign_in, make_rule, finance, db_session, make_ticket
):
    from app.core.security import hash_password
    from app.models.user import User

    busy = users["agent"]
    busy.department_id = finance.id

    idle = User(
        email="idle@nexora.test",
        name="Idle Agent",
        password_hash=hash_password("test-password-123"),
        role="agent",
        department_id=finance.id,
    )

    db_session.add_all([busy, idle])
    db_session.commit()
    db_session.refresh(idle)

    # Give the first agent two active tickets.
    make_ticket(created_by=users["user"].id, assigned_to=busy.id, status="open")
    make_ticket(
        created_by=users["user"].id,
        assigned_to=busy.id,
        status="in_progress",
    )

    make_rule(department_id=finance.id)

    ticket = sign_in("user").post(
        "/tickets",
        json={"title": "Charged twice", "description": "d"},
    ).json()

    assert ticket["assigned_to"] == idle.id


def test_closed_tickets_do_not_count_towards_load(
    users, sign_in, make_rule, finance, db_session, make_ticket
):
    from app.core.security import hash_password
    from app.models.user import User

    first = users["agent"]
    first.department_id = finance.id

    second = User(
        email="second@nexora.test",
        name="Second Agent",
        password_hash=hash_password("test-password-123"),
        role="agent",
        department_id=finance.id,
    )

    db_session.add_all([first, second])
    db_session.commit()
    db_session.refresh(second)

    # Finished work should not make an agent look busy.
    for status in ["closed", "resolved", "cancelled"]:
        make_ticket(
            created_by=users["user"].id,
            assigned_to=first.id,
            status=status,
        )

    make_ticket(created_by=users["user"].id, assigned_to=second.id, status="open")

    make_rule(department_id=finance.id)

    ticket = sign_in("user").post(
        "/tickets",
        json={"title": "Charged twice", "description": "d"},
    ).json()

    assert ticket["assigned_to"] == first.id


def test_no_agent_in_department_leaves_ticket_unassigned(
    users, sign_in, make_rule, finance
):
    make_rule(department_id=finance.id)

    ticket = sign_in("user").post(
        "/tickets",
        json={"title": "Charged twice", "description": "d"},
    ).json()

    assert ticket["department_id"] == finance.id
    assert ticket["assigned_to"] is None


def test_agents_outside_the_department_are_not_picked(
    users, sign_in, make_rule, finance
):
    # The agent fixture has no department, so it must not be chosen.
    make_rule(department_id=finance.id)

    ticket = sign_in("user").post(
        "/tickets",
        json={"title": "Charged twice", "description": "d"},
    ).json()

    assert ticket["assigned_to"] is None


# --- Rule administration -------------------------------------------------


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 201), ("manager", 403), ("agent", 403), ("user", 403)],
)
def test_only_admin_creates_rules(role, expected, users, sign_in):
    client = sign_in(role)

    response = client.post(
        "/rules",
        json={"name": "R", "keywords": "vpn", "priority": "low"},
    )

    assert response.status_code == expected


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 200), ("manager", 200), ("agent", 403), ("user", 403)],
)
def test_managers_can_read_rules(role, expected, users, sign_in):
    client = sign_in(role)

    assert client.get("/rules").status_code == expected


def test_rule_dry_run_explains_the_decision(
    users, sign_in, make_rule, finance, payments
):
    rule = make_rule(
        name="Payments to Finance",
        category_id=payments.id,
        department_id=finance.id,
        priority="high",
    )

    client = sign_in("manager")

    response = client.post(
        "/rules/test",
        json={"title": "Customer has been charged twice", "description": ""},
    ).json()

    assert response["matched"] is True
    assert response["rule_id"] == rule.id
    assert response["rule_name"] == "Payments to Finance"
    assert response["priority"] == "high"
    assert response["department_id"] == finance.id


def test_rule_dry_run_reports_no_match(users, sign_in, make_rule):
    make_rule(keywords="refund")

    client = sign_in("manager")

    response = client.post(
        "/rules/test",
        json={"title": "Printer jam", "description": "paper stuck"},
    ).json()

    assert response["matched"] is False
    assert response["rule_id"] is None


def test_rule_targets_must_exist(users, sign_in):
    client = sign_in("admin")

    response = client.post(
        "/rules",
        json={"name": "Bad", "keywords": "x", "department_id": 999},
    )

    assert response.status_code == 404


# --- Notifications -------------------------------------------------------


def test_notifications_are_private_to_their_owner(
    users, sign_in, make_rule, finance, finance_agent
):
    make_rule(department_id=finance.id)

    sign_in("user").post(
        "/tickets",
        json={"title": "Charged twice", "description": "d"},
    )

    # The requester gets no notification; only the assignee does.
    assert sign_in("user").get("/notifications").json() == []

    sign_in("user").post("/auth/logout")

    assert len(sign_in("agent").get("/notifications").json()) == 1


def test_marking_read_updates_the_unread_count(
    users, sign_in, make_rule, finance, finance_agent
):
    make_rule(department_id=finance.id)

    sign_in("user").post(
        "/tickets",
        json={"title": "Charged twice", "description": "d"},
    )
    sign_in("user").post("/auth/logout")

    client = sign_in("agent")

    assert client.get("/notifications/unread-count").json()["unread"] == 1

    notification = client.get("/notifications").json()[0]
    read = client.patch(f"/notifications/{notification['id']}/read").json()

    assert read["read_at"] is not None
    assert client.get("/notifications/unread-count").json()["unread"] == 0


def test_cannot_read_someone_elses_notification(
    users, sign_in, make_rule, finance, finance_agent
):
    make_rule(department_id=finance.id)

    sign_in("user").post(
        "/tickets",
        json={"title": "Charged twice", "description": "d"},
    )
    sign_in("user").post("/auth/logout")

    notification = sign_in("agent").get("/notifications").json()[0]

    sign_in("agent").post("/auth/logout")

    assert sign_in("manager").patch(
        f"/notifications/{notification['id']}/read"
    ).status_code == 404
