from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_roles
from app.core.roles import Role
from app.core.workflow import TicketPriority
from app.models.sla import SLAPolicy
from app.models.user import User
from app.repositories.department_repository import get_department
from app.schemas.analytics import (
    Overview,
    SLAPolicyCreate,
    SLAPolicyResponse,
)
from app.services.analytics_service import (
    detect_anomalies,
    forecast_volume,
    overview,
    recurring_issues,
    resolution_performance,
    sla_performance,
    volume_trend,
    weekly_movements,
    workload_distribution,
)


router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
)


# Analytics aggregates the whole queue, so it is a leadership view.
analyst = require_roles(Role.MANAGER, Role.ADMIN)


@router.get("", response_model=Overview)
def get_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    return overview(db, current_user)


@router.get("/volume")
def get_volume(
    days: int = Query(default=30, ge=7, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    return volume_trend(db, current_user, days)


@router.get("/resolution")
def get_resolution(
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    return resolution_performance(db, current_user)


@router.get("/sla")
def get_sla(
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    return sla_performance(db, current_user)


@router.get("/workload")
def get_workload(
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    return workload_distribution(db, current_user)


@router.get("/recurring")
def get_recurring(
    days: int = Query(default=30, ge=7, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    return recurring_issues(db, current_user, days)


@router.get("/anomalies")
def get_anomalies(
    days: int = Query(default=28, ge=14, le=180),
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    return detect_anomalies(db, current_user, days)


@router.get("/weekly")
def get_weekly(
    weeks: int = Query(default=5, ge=2, le=26),
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    """Week-to-date movement per signal, compared like-for-like."""

    return weekly_movements(db, current_user, weeks)


@router.get("/forecast")
def get_forecast(
    history_days: int = Query(default=30, ge=7, le=365),
    horizon: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    return forecast_volume(db, current_user, history_days, horizon)


# --- SLA policy administration ------------------------------------------


@router.get("/sla-policies", response_model=list[SLAPolicyResponse])
def list_policies(
    db: Session = Depends(get_db),
    current_user: User = Depends(analyst),
):
    return db.query(SLAPolicy).order_by(SLAPolicy.id.asc()).all()


@router.post(
    "/sla-policies",
    response_model=SLAPolicyResponse,
    status_code=201,
)
def create_policy(
    policy_data: SLAPolicyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    if policy_data.priority not in {p.value for p in TicketPriority}:
        raise HTTPException(status_code=422, detail="Unknown priority")

    if policy_data.department_id is not None:
        if get_department(db, policy_data.department_id) is None:
            raise HTTPException(status_code=404, detail="Department not found")

    existing = (
        db.query(SLAPolicy)
        .filter(SLAPolicy.priority == policy_data.priority)
        .filter(SLAPolicy.department_id == policy_data.department_id)
        .first()
    )

    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="A policy already exists for this priority and department",
        )

    policy = SLAPolicy(**policy_data.model_dump())

    db.add(policy)
    db.commit()
    db.refresh(policy)

    return policy
