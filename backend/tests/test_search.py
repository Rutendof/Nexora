"""Search, filtering, sorting and pagination on the ticket list."""

from datetime import datetime, timedelta

import pytest


def titles(payload):
    return [item["title"] for item in payload["items"]]


# --- Envelope ------------------------------------------------------------


def test_list_returns_pagination_envelope(users, sign_in, make_ticket):
    for index in range(3):
        make_ticket(created_by=users["user"].id, title=f"Ticket {index}")

    client = sign_in("manager")
    payload = client.get("/tickets").json()

    assert payload["total"] == 3
    assert payload["page"] == 1
    assert payload["page_size"] == 25
    assert payload["pages"] == 1
    assert len(payload["items"]) == 3


def test_empty_result_still_returns_envelope(users, sign_in):
    client = sign_in("manager")
    payload = client.get("/tickets").json()

    assert payload == {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 25,
        "pages": 0,
    }


# --- Pagination ----------------------------------------------------------


def test_pages_split_and_count_correctly(users, sign_in, make_ticket):
    for index in range(10):
        make_ticket(created_by=users["user"].id, title=f"Ticket {index:02d}")

    client = sign_in("manager")

    first = client.get("/tickets?page=1&page_size=4").json()
    second = client.get("/tickets?page=2&page_size=4").json()
    third = client.get("/tickets?page=3&page_size=4").json()

    assert first["pages"] == 3
    assert first["total"] == 10
    assert len(first["items"]) == 4
    assert len(second["items"]) == 4
    assert len(third["items"]) == 2

    # No row appears on two pages.
    ids = [t["id"] for t in first["items"] + second["items"] + third["items"]]
    assert len(ids) == len(set(ids)) == 10


def test_page_beyond_the_end_is_empty_not_an_error(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id)

    client = sign_in("manager")
    payload = client.get("/tickets?page=9&page_size=25").json()

    assert payload["items"] == []
    assert payload["total"] == 1


@pytest.mark.parametrize("query", ["page=0", "page_size=0", "page_size=500"])
def test_invalid_pagination_parameters_are_rejected(query, users, sign_in):
    client = sign_in("manager")

    assert client.get(f"/tickets?{query}").status_code == 422


# --- Search --------------------------------------------------------------


def test_search_matches_title_and_description(users, sign_in, make_ticket, db_session):
    from app.models.ticket import Ticket

    db_session.add(
        Ticket(
            title="Printer offline",
            description="The device on floor two is unreachable",
            created_by=users["user"].id,
        )
    )
    db_session.add(
        Ticket(
            title="Laptop replacement",
            description="Battery swollen, printer unrelated",
            created_by=users["user"].id,
        )
    )
    db_session.add(
        Ticket(
            title="VPN access",
            description="Cannot connect from home",
            created_by=users["user"].id,
        )
    )
    db_session.commit()

    client = sign_in("manager")

    assert sorted(titles(client.get("/tickets?search=printer").json())) == [
        "Laptop replacement",
        "Printer offline",
    ]


def test_search_is_case_insensitive(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, title="Urgent Escalation")

    client = sign_in("manager")

    assert len(client.get("/tickets?search=URGENT").json()["items"]) == 1
    assert len(client.get("/tickets?search=urgent").json()["items"]) == 1


def test_search_with_no_matches_returns_empty(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, title="Something")

    client = sign_in("manager")

    assert client.get("/tickets?search=nonexistent").json()["total"] == 0


# --- Filtering -----------------------------------------------------------


def test_filter_by_status_and_priority(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, title="A", status="open", priority="high")
    make_ticket(created_by=users["user"].id, title="B", status="in_progress", priority="high")
    make_ticket(created_by=users["user"].id, title="C", status="open", priority="low")

    client = sign_in("manager")

    assert sorted(titles(client.get("/tickets?status=open").json())) == ["A", "C"]
    assert sorted(titles(client.get("/tickets?priority=high").json())) == ["A", "B"]
    assert titles(client.get("/tickets?status=open&priority=high").json()) == ["A"]


def test_filter_by_assignee_and_creator(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, assigned_to=users["agent"].id, title="Mine")
    make_ticket(created_by=users["admin"].id, title="Theirs")

    client = sign_in("manager")

    assert titles(
        client.get(f"/tickets?assigned_to={users['agent'].id}").json()
    ) == ["Mine"]

    assert titles(
        client.get(f"/tickets?created_by={users['admin'].id}").json()
    ) == ["Theirs"]


def test_filter_by_due_date(users, sign_in, make_ticket):
    soon = datetime.utcnow() + timedelta(days=1)
    later = datetime.utcnow() + timedelta(days=30)

    make_ticket(created_by=users["user"].id, title="Due soon", due_date=soon)
    make_ticket(created_by=users["user"].id, title="Due later", due_date=later)
    make_ticket(created_by=users["user"].id, title="No due date")

    client = sign_in("manager")
    cutoff = (datetime.utcnow() + timedelta(days=7)).isoformat()

    assert titles(client.get(f"/tickets?due_before={cutoff}").json()) == ["Due soon"]


def test_filters_cannot_widen_visibility(users, sign_in, make_ticket):
    make_ticket(created_by=users["admin"].id, title="Not yours")

    client = sign_in("user")

    # Filtering by another user's id must not expose their rows.
    payload = client.get(f"/tickets?created_by={users['admin'].id}").json()

    assert payload["total"] == 0


# --- Sorting -------------------------------------------------------------


def test_sort_by_priority_ascending(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, title="High", priority="high")
    make_ticket(created_by=users["user"].id, title="Low", priority="low")
    make_ticket(created_by=users["user"].id, title="Medium", priority="medium")

    client = sign_in("manager")
    payload = client.get("/tickets?sort_by=priority&order=asc").json()

    assert titles(payload) == ["High", "Low", "Medium"]


def test_default_sort_is_newest_first(users, sign_in, make_ticket):
    from app.models.ticket import Ticket

    older = make_ticket(created_by=users["user"].id, title="Older")
    newer = make_ticket(created_by=users["user"].id, title="Newer")

    client = sign_in("manager")
    ids = [t["id"] for t in client.get("/tickets").json()["items"]]

    assert ids == [newer.id, older.id]


def test_unknown_sort_field_falls_back_to_created_at(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id)

    client = sign_in("manager")

    assert client.get("/tickets?sort_by=nonsense").status_code == 200


def test_filter_unassigned_tickets(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, title="Waiting")
    make_ticket(
        created_by=users["user"].id,
        assigned_to=users["agent"].id,
        title="Owned",
    )

    client = sign_in("manager")

    assert titles(client.get("/tickets?unassigned=true").json()) == ["Waiting"]
    assert len(client.get("/tickets").json()["items"]) == 2


def test_unassigned_filter_respects_visibility(users, sign_in, make_ticket):
    make_ticket(created_by=users["admin"].id, title="Not yours")

    payload = sign_in("user").get("/tickets?unassigned=true").json()

    assert payload["total"] == 0
