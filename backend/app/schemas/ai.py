from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AIInsightResponse(BaseModel):
    id: int
    ticket_id: int
    kind: str
    payload: dict[str, Any]
    confidence: float | None
    provider: str
    applied_at: datetime | None
    applied_by: int | None
    created_at: datetime


class AIStatus(BaseModel):
    provider: str
    costs_money: bool
