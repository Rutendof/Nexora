from sqlalchemy.orm import Session

from app.core.security import (
    hash_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import (
    create_user,
    get_user_by_email,
)
from app.schemas.auth import UserRegister


def register_new_user(
    db: Session,
    user_data: UserRegister,
) -> User | None:
    existing_user = get_user_by_email(db, user_data.email)

    if existing_user is not None:
        return None

    return create_user(
        db,
        email=user_data.email,
        name=user_data.name,
        password_hash=hash_password(user_data.password),
    )


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> User | None:
    user = get_user_by_email(db, email)

    if user is None:
        return None

    if not verify_password(password, user.password_hash):
        return None

    return user
