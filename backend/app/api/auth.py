from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    decode_access_token,
)
from app.models.user import User
from app.repositories.user_repository import get_user
from app.schemas.auth import (
    UserLogin,
    UserRegister,
    UserResponse,
)
from app.services.auth_service import (
    authenticate_user,
    register_new_user,
)


router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    invalid_credentials = HTTPException(
        status_code=401,
        detail="Not authenticated",
    )

    token = request.cookies.get(settings.auth_cookie_name)

    if not token:
        raise invalid_credentials

    payload = decode_access_token(token)

    if payload is None:
        raise invalid_credentials

    subject = payload.get("sub")

    if subject is None or not subject.isdigit():
        raise invalid_credentials

    user = get_user(db, int(subject))

    if user is None:
        raise invalid_credentials

    return user


def set_auth_cookie(
    response: Response,
    user: User,
) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=create_access_token(str(user.id)),
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=201,
)
def register(
    user_data: UserRegister,
    response: Response,
    db: Session = Depends(get_db),
):
    user = register_new_user(db, user_data)

    if user is None:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists",
        )

    set_auth_cookie(response, user)

    return user


@router.post(
    "/login",
    response_model=UserResponse,
)
def login(
    credentials: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
):
    user = authenticate_user(
        db,
        credentials.email,
        credentials.password,
    )

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
        )

    set_auth_cookie(response, user)

    return user


@router.post(
    "/logout",
    status_code=204,
)
def logout(response: Response):
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path="/",
    )


@router.get(
    "/me",
    response_model=UserResponse,
)
def read_current_user(
    current_user: User = Depends(get_current_user),
):
    return current_user
