from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.core.permissions import require_roles
from app.core.roles import Role
from app.models.category import Category
from app.models.rule import RoutingRule
from app.models.ticket import Ticket
from app.models.user import User
from app.repositories.department_repository import get_department
from app.schemas.automation import (
    CategoryCreate,
    CategoryResponse,
    RuleCreate,
    RuleResponse,
    RuleTestRequest,
    RuleTestResponse,
    RuleUpdate,
)
from app.services.routing_service import find_matching_rule


categories_router = APIRouter(
    prefix="/categories",
    tags=["Categories"],
)

rules_router = APIRouter(
    prefix="/rules",
    tags=["Routing rules"],
)


# --- Categories ----------------------------------------------------------


@categories_router.get(
    "",
    response_model=list[CategoryResponse],
)
def list_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Category).order_by(Category.name.asc()).all()


@categories_router.post(
    "",
    response_model=CategoryResponse,
    status_code=201,
)
def create_category(
    category_data: CategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    existing = (
        db.query(Category)
        .filter(Category.name == category_data.name)
        .first()
    )

    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="A category with this name already exists",
        )

    category = Category(
        name=category_data.name,
        description=category_data.description,
    )

    db.add(category)
    db.commit()
    db.refresh(category)

    return category


# --- Routing rules -------------------------------------------------------


def validate_rule_targets(
    db: Session,
    category_id: int | None,
    department_id: int | None,
) -> None:
    if category_id is not None:
        if db.query(Category).filter(Category.id == category_id).first() is None:
            raise HTTPException(
                status_code=404,
                detail="Category not found",
            )

    if department_id is not None:
        if get_department(db, department_id) is None:
            raise HTTPException(
                status_code=404,
                detail="Department not found",
            )


@rules_router.get(
    "",
    response_model=list[RuleResponse],
)
def list_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.MANAGER, Role.ADMIN)
    ),
):
    return (
        db.query(RoutingRule)
        .order_by(RoutingRule.position.asc(), RoutingRule.id.asc())
        .all()
    )


@rules_router.post(
    "",
    response_model=RuleResponse,
    status_code=201,
)
def create_rule(
    rule_data: RuleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    validate_rule_targets(db, rule_data.category_id, rule_data.department_id)

    rule = RoutingRule(**rule_data.model_dump())

    db.add(rule)
    db.commit()
    db.refresh(rule)

    return rule


@rules_router.patch(
    "/{rule_id}",
    response_model=RuleResponse,
)
def update_rule(
    rule_id: int,
    rule_data: RuleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    rule = db.query(RoutingRule).filter(RoutingRule.id == rule_id).first()

    if rule is None:
        raise HTTPException(
            status_code=404,
            detail="Rule not found",
        )

    updates = rule_data.model_dump(exclude_unset=True)

    validate_rule_targets(
        db,
        updates.get("category_id"),
        updates.get("department_id"),
    )

    for field, value in updates.items():
        setattr(rule, field, value)

    db.add(rule)
    db.commit()
    db.refresh(rule)

    return rule


@rules_router.delete(
    "/{rule_id}",
    status_code=204,
)
def delete_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    rule = db.query(RoutingRule).filter(RoutingRule.id == rule_id).first()

    if rule is None:
        raise HTTPException(
            status_code=404,
            detail="Rule not found",
        )

    db.delete(rule)
    db.commit()


@rules_router.post(
    "/test",
    response_model=RuleTestResponse,
)
def test_rules(
    probe: RuleTestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.MANAGER, Role.ADMIN)
    ),
):
    """Dry-run the rule set against sample text without creating a ticket."""

    candidate = Ticket(
        title=probe.title,
        description=probe.description,
    )

    rule = find_matching_rule(db, candidate)

    if rule is None:
        return RuleTestResponse(
            matched=False,
            rule_id=None,
            rule_name=None,
            category_id=None,
            department_id=None,
            priority=None,
        )

    return RuleTestResponse(
        matched=True,
        rule_id=rule.id,
        rule_name=rule.name,
        category_id=rule.category_id,
        department_id=rule.department_id,
        priority=rule.priority,
    )
