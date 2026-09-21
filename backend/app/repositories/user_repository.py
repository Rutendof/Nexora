from sqlalchemy.orm import Session

from app.models.user import User


def create_user(
    db: Session,
    email: str,
    name: str,
    password_hash: str,
) -> User:
    user = User(
        email=email,
        name=name,
        password_hash=password_hash,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


def get_user_by_email(
    db: Session,
    email: str,
) -> User | None:
    return (
        db.query(User)
        .filter(User.email == email)
        .first()
    )


def get_user(
    db: Session,
    user_id: int,
) -> User | None:
    return (
        db.query(User)
        .filter(User.id == user_id)
        .first()
    )


def get_users(db: Session) -> list[User]:
    return db.query(User).order_by(User.created_at.asc()).all()


def set_user_role(
    db: Session,
    user: User,
    role: str,
) -> User:
    user.role = role

    db.add(user)
    db.commit()
    db.refresh(user)

    return user
