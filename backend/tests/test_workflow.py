"""Ticket lifecycle: transitions, timestamps, comments, activity."""

import pytest

from app.core.workflow import allowed_next, can_transition


# --- State machine, in isolation -----------------------------------------


@pytest.mark.parametrize(
    "current,target,expected",
    [
        ("open", "in_progress", True),
        ("open", "cancelled", True),
        ("open", "resolved", False),
        ("open", "closed", False),
        ("in_progress", "resolved", True),
        ("in_progress", "open", True),
        ("in_progress", "closed", False),
        ("resolved", "closed", True),
        ("resolved", "open", True),
        ("closed", "open", False),
        ("closed", "in_progress", False),
        ("cancelled", "open", False),
        ("open", "banana", False),
    ],
)
def test_transition_rules(current, target, expected):
    assert can_transition(current, target) is expected


def test_terminal_states_have_no_exits():
    assert allowed_next("closed") == []
    assert allowed_next("cancelled") == []


# --- Transitions over HTTP -----------------------------------------------


def test_full_lifecycle_open_to_closed(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")

    for target in ["in_progress", "resolved", "closed"]:
        response = client.patch(
            f"/tickets/{ticket.id}/status",
            json={"status": target},
        )

        assert response.status_code == 200, response.text
        assert response.json()["status"] == target


def test_illegal_jump_is_rejected(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")
    response = client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "closed"},
    )

    assert response.status_code == 422
    assert "open to closed" in response.json()["detail"]


def test_closed_ticket_is_terminal(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id, status="closed")

    client = sign_in("admin")
    response = client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "open"},
    )

    assert response.status_code == 422


def test_resolved_ticket_can_be_reopened(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id, status="resolved")

    client = sign_in("manager")
    response = client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "open"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "open"


# --- Lifecycle timestamps ------------------------------------------------


def test_resolved_and_closed_timestamps_are_stamped(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")

    client.patch(f"/tickets/{ticket.id}/status", json={"status": "in_progress"})

    resolved = client.patch(
        f"/tickets/{ticket.id}/status", json={"status": "resolved"}
    ).json()

    assert resolved["resolved_at"] is not None
    assert resolved["closed_at"] is None

    closed = client.patch(
        f"/tickets/{ticket.id}/status", json={"status": "closed"}
    ).json()

    assert closed["closed_at"] is not None


def test_reopening_clears_lifecycle_timestamps(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id, status="resolved")

    client = sign_in("manager")

    reopened = client.patch(
        f"/tickets/{ticket.id}/status", json={"status": "open"}
    ).json()

    assert reopened["resolved_at"] is None
    assert reopened["closed_at"] is None


def test_new_tickets_start_open_with_no_lifecycle_stamps(users, sign_in):
    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={"title": "Fresh", "description": "Brand new"},
    ).json()

    assert ticket["status"] == "open"
    assert ticket["resolved_at"] is None
    assert ticket["closed_at"] is None
    assert ticket["updated_at"] is not None


def test_transitions_endpoint_reflects_current_state(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id, status="resolved")

    client = sign_in("manager")
    response = client.get(f"/tickets/{ticket.id}/transitions")

    assert response.status_code == 200
    assert response.json() == ["closed", "open"]


def test_transitions_endpoint_is_empty_without_permission(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("user")

    assert client.get(f"/tickets/{ticket.id}/transitions").json() == []


# --- Activity history ----------------------------------------------------


def test_creation_is_recorded_in_activity(users, sign_in):
    client = sign_in("user")

    ticket = client.post(
        "/tickets",
        json={"title": "Tracked", "description": "d"},
    ).json()

    activity = client.get(f"/tickets/{ticket['id']}/activity").json()

    assert len(activity) == 1
    assert activity[0]["field"] == "status"
    assert activity[0]["old_value"] is None
    assert activity[0]["new_value"] == "open"


def test_status_priority_and_assignment_are_recorded(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")

    client.patch(f"/tickets/{ticket.id}/status", json={"status": "in_progress"})
    client.patch(f"/tickets/{ticket.id}/priority", json={"priority": "high"})
    client.patch(
        f"/tickets/{ticket.id}/assign",
        json={"assigned_to": users["agent"].id},
    )

    activity = client.get(f"/tickets/{ticket.id}/activity").json()
    changes = [(a["field"], a["old_value"], a["new_value"]) for a in activity]

    assert ("status", "open", "in_progress") in changes
    assert ("priority", "medium", "high") in changes
    assert ("assigned_to", None, str(users["agent"].id)) in changes
    assert all(a["actor_id"] == users["manager"].id for a in activity)


def test_no_op_updates_are_not_recorded(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id, priority="high")

    client = sign_in("manager")
    client.patch(f"/tickets/{ticket.id}/priority", json={"priority": "high"})

    activity = client.get(f"/tickets/{ticket.id}/activity").json()

    assert activity == []


def test_activity_is_hidden_from_users_without_ticket_access(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["admin"].id)

    client = sign_in("user")

    assert client.get(f"/tickets/{ticket.id}/activity").status_code == 404


# --- Comments ------------------------------------------------------------


def test_comment_round_trip(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("user")

    created = client.post(
        f"/tickets/{ticket.id}/comments",
        json={"body": "Any progress on this?"},
    )

    assert created.status_code == 201
    assert created.json()["author_id"] == users["user"].id

    comments = client.get(f"/tickets/{ticket.id}/comments").json()

    assert [c["body"] for c in comments] == ["Any progress on this?"]


def test_comments_follow_ticket_visibility(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["admin"].id)

    client = sign_in("user")

    assert client.get(f"/tickets/{ticket.id}/comments").status_code == 404
    assert client.post(
        f"/tickets/{ticket.id}/comments", json={"body": "sneaky"}
    ).status_code == 404


def test_empty_comment_is_rejected(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("user")

    assert client.post(
        f"/tickets/{ticket.id}/comments", json={"body": ""}
    ).status_code == 422
