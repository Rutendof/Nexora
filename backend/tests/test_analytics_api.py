"""Analytics endpoints: correctness, RBAC scoping, and the headline claim."""

from datetime import datetime, timedelta

import pytest


@pytest.fixture
def finance(db_session):
    from app.models.department import Department

    department = Department(name="Finance", description="Billing")

    db_session.add(department)
    db_session.commit()
    db_session.refresh(department)

    return department


@pytest.fixture
def payments(db_session):
    from app.models.category import Category

    category = Category(name="Payments", description="Charges and refunds")

    db_session.add(category)
    db_session.commit()
    db_session.refresh(category)

    return category


@pytest.fixture
def history(db_session, users, payments, finance):
    """28 quiet days of payments tickets, then a spike today."""

    from app.models.ticket import Ticket

    def _history(baseline_per_day: int = 4, today: int = 40, days: int = 28):
        midnight = datetime.utcnow().replace(
            hour=12, minute=0, second=0, microsecond=0
        )

        for day_offset in range(days, 0, -1):
            created_at = midnight - timedelta(days=day_offset)

            for _ in range(baseline_per_day):
                db_session.add(
                    Ticket(
                        title="Routine payment query",
                        description="Standard billing question",
                        status="open",
                        priority="medium",
                        category_id=payments.id,
                        department_id=finance.id,
                        created_by=users["user"].id,
                        created_at=created_at,
                        updated_at=created_at,
                    )
                )

        for _ in range(today):
            db_session.add(
                Ticket(
                    title="Customer has been charged twice",
                    description="Duplicate charge",
                    status="open",
                    priority="high",
                    category_id=payments.id,
                    department_id=finance.id,
                    created_by=users["user"].id,
                    created_at=midnight,
                    updated_at=midnight,
                )
            )

        db_session.commit()

    return _history


# --- Access --------------------------------------------------------------


def test_analytics_requires_authentication(client):
    assert client.get("/analytics").status_code == 401


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 200), ("manager", 200), ("agent", 403), ("user", 403)],
)
def test_analytics_is_a_leadership_view(role, expected, users, sign_in):
    assert sign_in(role).get("/analytics").status_code == expected


def test_analytics_is_scoped_to_visible_tickets(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id)
    make_ticket(created_by=users["admin"].id)

    # A manager sees everything, so the volume total is the full set.
    volume = sign_in("manager").get("/analytics/volume").json()

    assert volume["total"] == 2


# --- Volume --------------------------------------------------------------


def test_volume_series_is_zero_filled(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id)

    volume = sign_in("manager").get("/analytics/volume?days=14").json()

    assert len(volume["points"]) == 14
    assert all("date" in point and "count" in point for point in volume["points"])
    assert volume["total"] == 1


def test_volume_window_is_validated(users, sign_in):
    client = sign_in("manager")

    assert client.get("/analytics/volume?days=3").status_code == 422
    assert client.get("/analytics/volume?days=400").status_code == 422


def test_empty_system_returns_zeroes_not_errors(users, sign_in):
    volume = sign_in("manager").get("/analytics/volume").json()

    assert volume["total"] == 0
    assert volume["daily_mean"] == 0.0


# --- Resolution ----------------------------------------------------------


def test_resolution_reports_median_and_p90(users, sign_in, db_session, finance):
    from app.models.ticket import Ticket

    created = datetime.utcnow() - timedelta(days=2)

    for hours in [1, 2, 3, 4, 40]:
        db_session.add(
            Ticket(
                title="Resolved",
                description="d",
                status="resolved",
                department_id=finance.id,
                created_by=users["user"].id,
                created_at=created,
                updated_at=created,
                resolved_at=created + timedelta(hours=hours),
            )
        )

    db_session.commit()

    resolution = sign_in("manager").get("/analytics/resolution").json()
    overall = resolution["overall"]

    assert overall["count"] == 5
    # The median resists the 40-hour outlier that drags the mean up.
    assert overall["median_minutes"] == pytest.approx(180, abs=1)
    assert overall["mean_minutes"] > overall["median_minutes"]
    assert "Finance" in resolution["by_department"]


def test_resolution_handles_no_resolved_tickets(users, sign_in, make_ticket):
    make_ticket(created_by=users["user"].id)

    overall = sign_in("manager").get("/analytics/resolution").json()["overall"]

    assert overall["count"] == 0
    assert overall["median_minutes"] is None


# --- SLA -----------------------------------------------------------------


def test_sla_reports_unconfigured_rather_than_guessing(users, sign_in):
    sla = sign_in("manager").get("/analytics/sla").json()

    assert sla["configured"] is False
    assert sla["overall"] is None


def test_sla_compliance_is_computed(users, sign_in, db_session):
    from app.models.sla import SLAPolicy
    from app.models.ticket import Ticket

    db_session.add(
        SLAPolicy(
            priority="high",
            response_minutes=60,
            resolution_minutes=240,
        )
    )

    created = datetime.utcnow() - timedelta(days=1)

    # Two inside target, one outside.
    for hours in [1, 2, 10]:
        db_session.add(
            Ticket(
                title="High priority",
                description="d",
                status="resolved",
                priority="high",
                created_by=users["user"].id,
                created_at=created,
                updated_at=created,
                resolved_at=created + timedelta(hours=hours),
            )
        )

    db_session.commit()

    sla = sign_in("manager").get("/analytics/sla").json()

    assert sla["configured"] is True
    assert sla["by_priority"]["high"]["measured"] == 3
    assert sla["by_priority"]["high"]["met"] == 2
    assert sla["by_priority"]["high"]["compliance_percent"] == pytest.approx(66.7)


def test_overdue_unresolved_ticket_counts_as_a_breach(users, sign_in, db_session):
    from app.models.sla import SLAPolicy
    from app.models.ticket import Ticket

    db_session.add(
        SLAPolicy(priority="urgent", response_minutes=30, resolution_minutes=60)
    )

    created = datetime.utcnow() - timedelta(hours=8)

    db_session.add(
        Ticket(
            title="Still open, long past target",
            description="d",
            status="open",
            priority="urgent",
            created_by=users["user"].id,
            created_at=created,
            updated_at=created,
        )
    )
    db_session.commit()

    sla = sign_in("manager").get("/analytics/sla").json()

    assert sla["by_priority"]["urgent"]["breached"] == 1


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 201), ("manager", 403), ("agent", 403), ("user", 403)],
)
def test_only_admin_creates_sla_policies(role, expected, users, sign_in):
    response = sign_in(role).post(
        "/analytics/sla-policies",
        json={
            "priority": "high",
            "response_minutes": 60,
            "resolution_minutes": 240,
        },
    )

    assert response.status_code == expected


def test_duplicate_sla_policy_is_rejected(users, sign_in):
    client = sign_in("admin")

    body = {
        "priority": "high",
        "response_minutes": 60,
        "resolution_minutes": 240,
    }

    assert client.post("/analytics/sla-policies", json=body).status_code == 201
    assert client.post("/analytics/sla-policies", json=body).status_code == 409


def test_sla_policy_rejects_unknown_priority(users, sign_in):
    response = sign_in("admin").post(
        "/analytics/sla-policies",
        json={
            "priority": "catastrophic",
            "response_minutes": 60,
            "resolution_minutes": 240,
        },
    )

    assert response.status_code == 422


# --- Workload ------------------------------------------------------------


def test_workload_lists_every_agent_including_idle_ones(
    users, sign_in, make_ticket
):
    make_ticket(created_by=users["user"].id, assigned_to=users["agent"].id)

    workload = sign_in("manager").get("/analytics/workload").json()
    names = {row["name"]: row["active_tickets"] for row in workload["agents"]}

    assert names["Agent Account"] == 1
    # The manager carries none, and must still appear.
    assert names["Manager Account"] == 0


def test_workload_flags_an_imbalanced_queue(users, sign_in, make_ticket):
    for _ in range(8):
        make_ticket(created_by=users["user"].id, assigned_to=users["agent"].id)

    balance = sign_in("manager").get("/analytics/workload").json()["balance"]

    assert balance["max_load"] == 8
    assert balance["min_load"] == 0
    assert balance["imbalanced"] is True


def test_resolved_tickets_do_not_count_as_workload(users, sign_in, make_ticket):
    make_ticket(
        created_by=users["user"].id,
        assigned_to=users["agent"].id,
        status="closed",
    )

    workload = sign_in("manager").get("/analytics/workload").json()
    names = {row["name"]: row["active_tickets"] for row in workload["agents"]}

    assert names["Agent Account"] == 0


# --- Recurring issues ----------------------------------------------------

def test_recurring_issues_surface_repeated_terms(
    users, sign_in, make_ticket, payments
):
    for _ in range(5):
        make_ticket(
            created_by=users["user"].id,
            title="Printer jammed again",
            description="The printer keeps jamming",
        )

    make_ticket(created_by=users["user"].id, title="Unrelated one off")

    recurring = sign_in("manager").get("/analytics/recurring").json()
    terms = {theme["term"]: theme["tickets"] for theme in recurring["themes"]}

    assert terms.get("printer") == 5
    # A term appearing in a single ticket is not "recurring".
    assert "unrelated" not in terms


def test_recurring_counts_each_term_once_per_ticket(users, sign_in, make_ticket):
    make_ticket(
        created_by=users["user"].id,
        title="refund refund refund",
        description="refund refund refund refund",
    )
    make_ticket(created_by=users["user"].id, title="refund please", description="x")

    recurring = sign_in("manager").get("/analytics/recurring").json()
    terms = {theme["term"]: theme["tickets"] for theme in recurring["themes"]}

    # Two tickets mention it, however many times each repeats the word.
    assert terms.get("refund") == 2


# --- Anomalies: the headline claim ---------------------------------------


def test_payments_spike_is_detected_and_described(
    users, sign_in, history, payments
):
    history(baseline_per_day=4, today=40)

    result = sign_in("manager").get("/analytics/anomalies").json()

    labels = [item["label"] for item in result["anomalies"]]

    assert "Payments requests" in labels

    spike = next(
        item for item in result["anomalies"] if item["label"] == "Payments requests"
    )

    assert spike["direction"] == "up"
    assert spike["change_percent"] > 100
    assert spike["p_value"] < 0.01
    assert "increased" in spike["summary"]


def test_steady_traffic_produces_no_anomalies(users, sign_in, history):
    history(baseline_per_day=4, today=4)

    result = sign_in("manager").get("/analytics/anomalies").json()

    assert result["anomalies"] == []


def test_anomalies_on_an_empty_system_are_empty(users, sign_in):
    result = sign_in("manager").get("/analytics/anomalies").json()

    assert result["anomalies"] == []


# --- Forecast ------------------------------------------------------------


def test_forecast_returns_the_requested_horizon(users, sign_in, history):
    history(baseline_per_day=4, today=4)

    forecast = sign_in("manager").get(
        "/analytics/forecast?horizon=5"
    ).json()

    assert len(forecast["points"]) == 5
    assert forecast["method"] == "holt-linear"
    assert all(point["expected"] >= 0 for point in forecast["points"])


def test_forecast_on_no_history_is_honest_about_it(users, sign_in):
    forecast = sign_in("manager").get("/analytics/forecast").json()

    assert forecast["confidence"] in {"low", "medium", "none"}
    assert all(point["expected"] >= 0 for point in forecast["points"])


# --- Overview ------------------------------------------------------------


def test_overview_returns_every_section(users, sign_in, history):
    history(baseline_per_day=3, today=3)

    overview = sign_in("manager").get("/analytics").json()

    for section in [
        "volume",
        "resolution",
        "sla",
        "workload",
        "recurring",
        "anomalies",
        "forecast",
    ]:
        assert section in overview


# --- Seasonality and weekly movement over HTTP ---------------------------


def test_anomalies_report_seasonality(users, sign_in, history):
    history(baseline_per_day=4, today=4)

    result = sign_in("manager").get("/analytics/anomalies").json()

    assert "seasonality" in result
    assert "date" in result
    assert "strength" in result["seasonality"]


def test_weekly_endpoint_compares_like_for_like(users, sign_in, history):
    history(baseline_per_day=4, today=4)

    result = sign_in("manager").get("/analytics/weekly").json()

    assert result["comparison_weeks"] == 4
    assert 1 <= result["days_elapsed"] <= 7
    assert any(
        movement["label"] == "Overall ticket volume"
        for movement in result["movements"]
    )


def test_weekly_endpoint_validates_its_window(users, sign_in):
    client = sign_in("manager")

    assert client.get("/analytics/weekly?weeks=1").status_code == 422
    assert client.get("/analytics/weekly?weeks=99").status_code == 422


@pytest.mark.parametrize(
    "role,expected",
    [("admin", 200), ("manager", 200), ("agent", 403), ("user", 403)],
)
def test_weekly_is_a_leadership_view(role, expected, users, sign_in):
    assert sign_in(role).get("/analytics/weekly").status_code == expected


def test_overview_includes_weekly(users, sign_in, history):
    history(baseline_per_day=3, today=3)

    overview = sign_in("manager").get("/analytics").json()

    assert "weekly" in overview
    assert "movements" in overview["weekly"]
