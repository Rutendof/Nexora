from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.stats import TicketStats
from app.services.stats_service import build_ticket_stats


router = APIRouter(
    prefix="/stats",
    tags=["Stats"],
)


@router.get(
    "",
    response_model=TicketStats,
)
def get_ticket_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return build_ticket_stats(db, current_user)
