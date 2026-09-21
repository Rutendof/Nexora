from sqlalchemy.orm import Session

from app.models.department import Department


def create_department(
    db: Session,
    name: str,
    description: str | None,
) -> Department:
    department = Department(name=name, description=description)

    db.add(department)
    db.commit()
    db.refresh(department)

    return department


def get_departments(db: Session) -> list[Department]:
    return db.query(Department).order_by(Department.name.asc()).all()


def get_department(
    db: Session,
    department_id: int,
) -> Department | None:
    return (
        db.query(Department)
        .filter(Department.id == department_id)
        .first()
    )


def get_department_by_name(
    db: Session,
    name: str,
) -> Department | None:
    return (
        db.query(Department)
        .filter(Department.name == name)
        .first()
    )


def save_department(
    db: Session,
    department: Department,
) -> Department:
    db.add(department)
    db.commit()
    db.refresh(department)

    return department
