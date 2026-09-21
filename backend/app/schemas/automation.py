from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=255)


class CategoryResponse(BaseModel):
    id: int
    name: str
    description: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    keywords: str = Field(min_length=1)
    category_id: int | None = None
    department_id: int | None = None
    priority: Literal["low", "medium", "high", "urgent"] | None = None
    position: int = 100
    is_active: bool = True


class RuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    keywords: str | None = Field(default=None, min_length=1)
    category_id: int | None = None
    department_id: int | None = None
    priority: Literal["low", "medium", "high", "urgent"] | None = None
    position: int | None = None
    is_active: bool | None = None


class RuleResponse(BaseModel):
    id: int
    name: str
    keywords: str
    category_id: int | None
    department_id: int | None
    priority: str | None
    position: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RuleTestRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""


class RuleTestResponse(BaseModel):
    matched: bool
    rule_id: int | None
    rule_name: str | None
    category_id: int | None
    department_id: int | None
    priority: str | None


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    ticket_id: int | None
    message: str
    read_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UnreadCount(BaseModel):
    unread: int
