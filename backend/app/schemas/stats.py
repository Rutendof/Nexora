from pydantic import BaseModel


class TicketStats(BaseModel):
    total: int
    by_status: dict[str, int]
    by_priority: dict[str, int]
    overdue: int
    unassigned: int
    resolved_count: int
    median_resolution_seconds: float | None
