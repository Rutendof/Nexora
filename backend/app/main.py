from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.ai import router as ai_router
from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router
from app.api.automation import (
    categories_router,
    rules_router,
)
from app.api.departments import router as departments_router
from app.api.notifications import router as notifications_router
from app.api.stats import router as stats_router
from app.api.tickets import router as tickets_router
from app.api.users import router as users_router
from app.core.config import settings
from app.models.activity import TicketActivity
from app.models.category import Category
from app.models.comment import TicketComment
from app.models.insight import AIInsight
from app.models.notification import Notification
from app.models.rule import RoutingRule
from app.models.sla import SLAPolicy
from app.models.department import Department
from app.models.user import User
from app.models.ticket import Ticket


app = FastAPI(
    title="Nexora API",
    description="AI-powered operations and workflow automation platform.",
    version="0.1.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(ai_router)
app.include_router(analytics_router)
app.include_router(auth_router)
app.include_router(categories_router)
app.include_router(departments_router)
app.include_router(notifications_router)
app.include_router(rules_router)
app.include_router(stats_router)
app.include_router(tickets_router)
app.include_router(users_router)


@app.get("/")
def root():
    return {
        "name": "Nexora API",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }