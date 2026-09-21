from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    department_id: int | None = None
    category_id: int | None = None
    due_date: datetime | None = None


class TicketResponse(BaseModel):
    id: int
    title: str
    description: str
    status: str
    priority: str
    created_by: int | None
    assigned_to: int | None
    department_id: int | None
    category_id: int | None
    due_date: datetime | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    closed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class TicketAssign(BaseModel):
    assigned_to: int | None


class TicketPriorityUpdate(BaseModel):
    priority: Literal["low", "medium", "high", "urgent"]


class TicketStatusUpdate(BaseModel):
    status: Literal[
        "open", "in_progress", "resolved", "closed", "cancelled"
    ]


class TicketDetailsUpdate(BaseModel):
    department_id: int | None = None
    category_id: int | None = None
    due_date: datetime | None = None


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class CommentResponse(BaseModel):
    id: int
    ticket_id: int
    author_id: int | None
    body: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ActivityResponse(BaseModel):
    id: int
    ticket_id: int
    actor_id: int | None
    field: str
    old_value: str | None
    new_value: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


ItemType = TypeVar("ItemType")


class Page(BaseModel, Generic[ItemType]):
    items: list[ItemType]
    total: int
    page: int
    page_size: int
    pages: int
