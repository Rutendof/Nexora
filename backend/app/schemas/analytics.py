from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SLAPolicyCreate(BaseModel):
    priority: str
    department_id: int | None = None
    response_minutes: int = Field(gt=0)
    resolution_minutes: int = Field(gt=0)


class SLAPolicyResponse(BaseModel):
    id: int
    priority: str
    department_id: int | None
    response_minutes: int
    resolution_minutes: int

    model_config = ConfigDict(from_attributes=True)


class AnalyticsSection(BaseModel):
    """Analytics payloads are shape-varying by design; typed at the edges."""

    model_config = ConfigDict(extra="allow")


class Overview(BaseModel):
    volume: dict[str, Any]
    resolution: dict[str, Any]
    sla: dict[str, Any]
    workload: dict[str, Any]
    recurring: dict[str, Any]
    anomalies: dict[str, Any]
    weekly: dict[str, Any]
    forecast: dict[str, Any]
