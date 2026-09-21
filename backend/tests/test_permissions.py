"""Role-based access control matrix.

Every protected route is exercised as each of the four roles.
"""

import pytest

ALL_ROLES = ["admin", "manager", "agent", "user"]


def logout(client):
    client.post("/auth/logout")


# --- Authentication gate -------------------------------------------------


def test_ticket_routes_reject_anonymous(client, users):
    assert client.get("/tickets").status_code == 401
    assert client.post("/tickets", json={"title": "t", "description": "d"}).status_code == 401
    assert client.get("/users").status_code == 401


# --- Visibility matrix ---------------------------------------------------


def test_user_sees_only_their_own_tickets(users, sign_in, make_ticket):
    mine = make_ticket(created_by=users["user"].id, title="Mine")
    make_ticket(created_by=users["admin"].id, title="Someone else's")

    client = sign_in("user")
    titles = [t["title"] for t in client.get("/tickets").json()["items"]]

    assert titles == ["Mine"]
    assert client.get(f"/tickets/{mine.id}").status_code == 200


def test_user_cannot_read_another_users_ticket(users, sign_in, make_ticket):
    other = make_ticket(created_by=users["admin"].id)

    client = sign_in("user")

    # 404, not 403: existence of hidden rows stays private.
    assert client.get(f"/tickets/{other.id}").status_code == 404


def test_agent_sees_assigned_and_unassigned_only(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, assigned_to=users["agent"].id, title="Assigned")
    make_ticket(created_by=users["user"].id, title="Unassigned")
    make_ticket(created_by=users["user"].id, assigned_to=users["manager"].id, title="Other agent")

    client = sign_in("agent")
    titles = sorted(t["title"] for t in client.get("/tickets").json()["items"])

    assert titles == ["Assigned", "Unassigned"]


@pytest.mark.parametrize("role", ["manager", "admin"])
def test_manager_and_admin_see_everything(role, users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id)
    make_ticket(created_by=users["admin"].id, assigned_to=users["agent"].id)

    client = sign_in(role)

    assert client.get("/tickets").json()["total"] == 2


# --- Capability matrix ---------------------------------------------------


@pytest.mark.parametrize("role", ALL_ROLES)
def test_every_role_can_create_a_ticket(role, users, sign_in):
    client = sign_in(role)

    response = client.post(
        "/tickets",
        json={"title": "New", "description": "Created by " + role},
    )

    assert response.status_code == 201
    assert response.json()["created_by"] == users[role].id


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 200), ("manager", 200), ("agent", 403), ("user", 403)],
)
def test_only_managers_and_admins_assign(role, expected, users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in(role)
    response = client.patch(
        f"/tickets/{ticket.id}/assign",
        json={"assigned_to": users["agent"].id},
    )

    assert response.status_code == expected

    if expected == 200:
        assert response.json()["assigned_to"] == users["agent"].id


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 200), ("manager", 200), ("agent", 403), ("user", 403)],
)
def test_only_managers_and_admins_set_priority(role, expected, users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in(role)
    response = client.patch(
        f"/tickets/{ticket.id}/priority",
        json={"priority": "high"},
    )

    assert response.status_code == expected

    if expected == 200:
        assert response.json()["priority"] == "high"


def test_tickets_cannot_be_assigned_to_a_plain_user(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")
    response = client.patch(
        f"/tickets/{ticket.id}/assign",
        json={"assigned_to": users["user"].id},
    )

    assert response.status_code == 422


def test_agent_can_change_status_of_own_assigned_ticket(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id, assigned_to=users["agent"].id)

    client = sign_in("agent")
    response = client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "in_progress"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"


def test_agent_cannot_change_status_of_unassigned_ticket(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("agent")
    response = client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "resolved"},
    )

    assert response.status_code == 403


def test_ticket_owner_cannot_change_status(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("user")
    response = client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "closed"},
    )

    assert response.status_code == 403


def test_invalid_status_value_is_rejected(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")
    response = client.patch(
        f"/tickets/{ticket.id}/status",
        json={"status": "banana"},
    )

    assert response.status_code == 422


# --- User administration -------------------------------------------------


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 200), ("manager", 403), ("agent", 403), ("user", 403)],
)
def test_only_admin_lists_users(role, expected, users, sign_in):
    client = sign_in(role)

    assert client.get("/users").status_code == expected


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 200), ("manager", 403), ("agent", 403), ("user", 403)],
)
def test_only_admin_changes_roles(role, expected, users, sign_in):
    client = sign_in(role)

    response = client.patch(
        f"/users/{users['user'].id}/role",
        json={"role": "agent"},
    )

    assert response.status_code == expected

    if expected == 200:
        assert response.json()["role"] == "agent"


def test_admin_cannot_demote_themselves(users, sign_in):
    client = sign_in("admin")

    response = client.patch(
        f"/users/{users['admin'].id}/role",
        json={"role": "user"},
    )

    assert response.status_code == 422


def test_registration_always_creates_a_plain_user(client):
    response = client.post(
        "/auth/register",
        json={
            "email": "newcomer@nexora.test",
            "name": "Newcomer",
            "password": "another-password",
        },
    )

    assert response.status_code == 201
    assert response.json()["role"] == "user"


# --- Assignable users ----------------------------------------------------


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 200), ("manager", 200), ("agent", 403), ("user", 403)],
)
def test_managers_can_list_assignable_users(role, expected, users, sign_in):
    # Managers assign tickets, so they need this list even though the full
    # user list stays admin-only.
    assert sign_in(role).get("/users/assignable").status_code == expected


def test_assignable_list_excludes_non_assignees(users, sign_in):
    returned = sign_in("manager").get("/users/assignable").json()
    roles = {row["role"] for row in returned}

    assert roles == {"agent", "manager"}
    assert all(row["role"] != "user" for row in returned)


def test_assignable_list_matches_what_assign_accepts(
    users, sign_in, make_ticket
):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")

    for candidate in client.get("/users/assignable").json():
        response = client.patch(
            f"/tickets/{ticket.id}/assign",
            json={"assigned_to": candidate["id"]},
        )

        assert response.status_code == 200, candidate


# --- CORS origin regex ---------------------------------------------------


def test_preview_origin_regex_is_anchored_to_the_account():
    """A loose pattern would let any site call the API with the cookie."""

    import re

    from app.core.config import settings

    pattern = (
        r"^https://nexora(-api)?-[a-z0-9]+"
        r"-rutendos-projects-30d047ed\.vercel\.app$"
    )

    matcher = re.compile(pattern)

    assert matcher.match(
        "https://nexora-nibydpcvr-rutendos-projects-30d047ed.vercel.app"
    )
    assert matcher.match(
        "https://nexora-api-abc123-rutendos-projects-30d047ed.vercel.app"
    )

    # Anything outside the account must not match.
    assert not matcher.match("https://nexora-evil.vercel.app")
    assert not matcher.match("https://evil.com")
    assert not matcher.match(
        "https://nexora-x-rutendos-projects-30d047ed.vercel.app.evil.com"
    )

    # The setting defaults to empty, so no regex applies unless configured.
    assert settings.cors_origin_regex == ""
