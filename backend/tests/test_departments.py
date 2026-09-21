"""Department CRUD and its relationship to tickets."""

import pytest


@pytest.fixture
def department(db_session):
    from app.models.department import Department

    record = Department(name="Support", description="Front line")

    db_session.add(record)
    db_session.commit()
    db_session.refresh(record)

    return record


def test_any_authenticated_user_can_list_departments(department, users, sign_in):
    client = sign_in("user")
    response = client.get("/departments")

    assert response.status_code == 200
    assert [d["name"] for d in response.json()] == ["Support"]


def test_departments_require_authentication(client, department):
    assert client.get("/departments").status_code == 401


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 201), ("manager", 403), ("agent", 403), ("user", 403)],
)
def test_only_admin_creates_departments(role, expected, users, sign_in):
    client = sign_in(role)

    response = client.post(
        "/departments",
        json={"name": "Engineering", "description": "Builds things"},
    )

    assert response.status_code == expected


def test_duplicate_department_name_is_rejected(department, users, sign_in):
    client = sign_in("admin")

    response = client.post("/departments", json={"name": "Support"})

    assert response.status_code == 409


def test_admin_can_rename_a_department(department, users, sign_in):
    client = sign_in("admin")

    response = client.patch(
        f"/departments/{department.id}",
        json={"name": "Customer Support"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Customer Support"


def test_renaming_to_an_existing_name_conflicts(department, users, sign_in, db_session):
    from app.models.department import Department

    other = Department(name="Finance")
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)

    client = sign_in("admin")

    response = client.patch(
        f"/departments/{other.id}",
        json={"name": "Support"},
    )

    assert response.status_code == 409


def test_ticket_can_be_created_in_a_department(department, users, sign_in):
    client = sign_in("user")

    response = client.post(
        "/tickets",
        json={
            "title": "Routed",
            "description": "Needs support",
            "department_id": department.id,
        },
    )

    assert response.status_code == 201
    assert response.json()["department_id"] == department.id


def test_unknown_department_on_create_is_rejected(users, sign_in):
    client = sign_in("user")

    response = client.post(
        "/tickets",
        json={"title": "Bad route", "description": "d", "department_id": 999},
    )

    assert response.status_code == 404


def test_manager_can_move_a_ticket_between_departments(
    department, users, sign_in, make_ticket
):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")
    response = client.patch(
        f"/tickets/{ticket.id}",
        json={"department_id": department.id},
    )

    assert response.status_code == 200
    assert response.json()["department_id"] == department.id

    activity = client.get(f"/tickets/{ticket.id}/activity").json()
    fields = [a["field"] for a in activity]

    assert "department_id" in fields


@pytest.mark.parametrize("role", ["agent", "user"])
def test_non_managers_cannot_change_ticket_details(role, department, users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users[role].id)

    client = sign_in(role)
    response = client.patch(
        f"/tickets/{ticket.id}",
        json={"department_id": department.id},
    )

    assert response.status_code == 403


def test_filter_tickets_by_department(department, users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, title="In dept", department_id=department.id)
    make_ticket(created_by=users["user"].id, title="No dept")

    client = sign_in("manager")
    payload = client.get(f"/tickets?department_id={department.id}").json()

    assert [t["title"] for t in payload["items"]] == ["In dept"]


def test_due_date_can_be_set_and_is_recorded(users, sign_in, make_ticket):
    ticket = make_ticket(created_by=users["user"].id)

    client = sign_in("manager")
    response = client.patch(
        f"/tickets/{ticket.id}",
        json={"due_date": "2026-12-01T09:00:00"},
    )

    assert response.status_code == 200
    assert response.json()["due_date"].startswith("2026-12-01")

    fields = [a["field"] for a in client.get(f"/tickets/{ticket.id}/activity").json()]

    assert "due_date" in fields
