"""Dashboard metrics: correctness, zero-filling, and RBAC scoping."""

from datetime import datetime, timedelta

import pytest


def test_stats_require_authentication(client):
    assert client.get("/stats").status_code == 401


def test_empty_system_returns_zeroed_buckets(users, sign_in):
    client = sign_in("manager")
    stats = client.get("/stats").json()

    assert stats["total"] == 0
    assert stats["overdue"] == 0
    assert stats["unassigned"] == 0
    assert stats["median_resolution_seconds"] is None

    # Buckets are zero-filled, so the UI never has to guess a missing key.
    assert stats["by_status"] == {
        "open": 0,
        "in_progress": 0,
        "resolved": 0,
        "closed": 0,
        "cancelled": 0,
    }
    assert stats["by_priority"] == {
        "low": 0,
        "medium": 0,
        "high": 0,
        "urgent": 0,
    }


def test_status_and_priority_counts(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, status="open", priority="high")
    make_ticket(created_by=users["user"].id, status="open", priority="low")
    make_ticket(created_by=users["user"].id, status="in_progress", priority="high")
    make_ticket(created_by=users["user"].id, status="resolved", priority="urgent")

    client = sign_in("manager")
    stats = client.get("/stats").json()

    assert stats["total"] == 4
    assert stats["by_status"]["open"] == 2
    assert stats["by_status"]["in_progress"] == 1
    assert stats["by_status"]["resolved"] == 1
    assert stats["by_priority"] == {
        "low": 1,
        "medium": 0,
        "high": 2,
        "urgent": 1,
    }


def test_counts_sum_to_total(users, sign_in, make_ticket):
    for status in ["open", "in_progress", "resolved", "closed", "cancelled"]:
        make_ticket(created_by=users["user"].id, status=status)

    client = sign_in("manager")
    stats = client.get("/stats").json()

    assert sum(stats["by_status"].values()) == stats["total"]
    assert sum(stats["by_priority"].values()) == stats["total"]


# --- Operational health --------------------------------------------------


def test_overdue_counts_only_active_past_due_tickets(users, sign_in, make_ticket):
    past = datetime.utcnow() - timedelta(days=2)
    future = datetime.utcnow() + timedelta(days=2)

    make_ticket(created_by=users["user"].id, status="open", due_date=past)
    make_ticket(created_by=users["user"].id, status="in_progress", due_date=past)
    make_ticket(created_by=users["user"].id, status="open", due_date=future)
    make_ticket(created_by=users["user"].id, status="open")

    # Already finished: past due, but no longer outstanding work.
    make_ticket(created_by=users["user"].id, status="resolved", due_date=past)
    make_ticket(created_by=users["user"].id, status="closed", due_date=past)

    client = sign_in("manager")

    assert client.get("/stats").json()["overdue"] == 2


def test_unassigned_counts_only_active_tickets(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, status="open")
    make_ticket(created_by=users["user"].id, status="in_progress")
    make_ticket(
        created_by=users["user"].id,
        status="open",
        assigned_to=users["agent"].id,
    )
    make_ticket(created_by=users["user"].id, status="closed")

    client = sign_in("manager")

    assert client.get("/stats").json()["unassigned"] == 2


def test_median_resolution_time(users, sign_in, db_session):
    from app.models.ticket import Ticket

    created = datetime.utcnow() - timedelta(hours=10)

    for hours in [2, 4, 12]:
        db_session.add(
            Ticket(
                title=f"Resolved in {hours}h",
                description="d",
                status="resolved",
                created_by=users["user"].id,
                created_at=created,
                resolved_at=created + timedelta(hours=hours),
            )
        )

    db_session.commit()

    client = sign_in("manager")
    stats = client.get("/stats").json()

    assert stats["resolved_count"] == 3
    assert stats["median_resolution_seconds"] == pytest.approx(4 * 3600)


def test_unresolved_tickets_do_not_affect_median(users, sign_in, make_ticket, db_session):
    from app.models.ticket import Ticket

    created = datetime.utcnow() - timedelta(hours=5)

    db_session.add(
        Ticket(
            title="Resolved",
            description="d",
            status="resolved",
            created_by=users["user"].id,
            created_at=created,
            resolved_at=created + timedelta(hours=1),
        )
    )
    db_session.commit()

    make_ticket(created_by=users["user"].id, status="open")

    client = sign_in("manager")
    stats = client.get("/stats").json()

    assert stats["total"] == 2
    assert stats["resolved_count"] == 1
    assert stats["median_resolution_seconds"] == pytest.approx(3600)


# --- RBAC scoping --------------------------------------------------------


def test_stats_are_scoped_to_what_a_user_can_see(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, status="open")
    make_ticket(created_by=users["admin"].id, status="open")
    make_ticket(created_by=users["admin"].id, status="resolved")

    manager_stats = sign_in("manager").get("/stats").json()
    assert manager_stats["total"] == 3

    sign_in("manager").post("/auth/logout")

    user_stats = sign_in("user").get("/stats").json()
    assert user_stats["total"] == 1
    assert user_stats["by_status"]["open"] == 1
    assert user_stats["by_status"]["resolved"] == 0


def test_agent_stats_cover_assigned_and_unassigned(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id, assigned_to=users["agent"].id)
    make_ticket(created_by=users["user"].id)
    make_ticket(created_by=users["user"].id, assigned_to=users["manager"].id)

    client = sign_in("agent")

    assert client.get("/stats").json()["total"] == 2
