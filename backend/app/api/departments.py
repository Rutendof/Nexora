from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.core.permissions import require_roles
from app.core.roles import Role
from app.models.user import User
from app.repositories.department_repository import (
    create_department,
    get_department,
    get_department_by_name,
    get_departments,
    save_department,
)
from app.schemas.department import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
)


router = APIRouter(
    prefix="/departments",
    tags=["Departments"],
)


@router.get(
    "",
    response_model=list[DepartmentResponse],
)
def list_departments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_departments(db)


@router.post(
    "",
    response_model=DepartmentResponse,
    status_code=201,
)
def add_department(
    department_data: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    if get_department_by_name(db, department_data.name) is not None:
        raise HTTPException(
            status_code=409,
            detail="A department with this name already exists",
        )

    return create_department(
        db,
        department_data.name,
        department_data.description,
    )


@router.patch(
    "/{department_id}",
    response_model=DepartmentResponse,
)
def update_department(
    department_id: int,
    department_data: DepartmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    department = get_department(db, department_id)

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found",
        )

    fields_set = department_data.model_fields_set

    if "name" in fields_set and department_data.name is not None:
        existing = get_department_by_name(db, department_data.name)

        if existing is not None and existing.id != department.id:
            raise HTTPException(
                status_code=409,
                detail="A department with this name already exists",
            )

        department.name = department_data.name

    if "description" in fields_set:
        department.description = department_data.description

    return save_department(db, department)
