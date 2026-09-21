import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.roles import Role
from app.core.security import hash_password
from app.main import app
from app.models.activity import TicketActivity
from app.models.comment import TicketComment
from app.models.department import Department
from app.models.ticket import Ticket
from app.models.user import User


@pytest.fixture
def db_session():
    """Isolated in-memory database, rebuilt for every test."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    session = TestingSession()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def users(db_session):
    """One account per role, all sharing the same password."""

    created = {}

    for role in Role:
        user = User(
            email=f"{role.value}@nexora.test",
            name=f"{role.value.title()} Account",
            password_hash=hash_password("test-password-123"),
            role=role.value,
        )

        db_session.add(user)
        created[role.value] = user

    db_session.commit()

    for user in created.values():
        db_session.refresh(user)

    return created


@pytest.fixture
def sign_in(client):
    def _sign_in(role: str):
        response = client.post(
            "/auth/login",
            json={
                "email": f"{role}@nexora.test",
                "password": "test-password-123",
            },
        )

        assert response.status_code == 200, response.text

        return client

    return _sign_in


@pytest.fixture
def make_ticket(db_session):
    def _make_ticket(
        created_by=None,
        assigned_to=None,
        title="Ticket",
        description="Fixture ticket",
        status="open",
        priority="medium",
        department_id=None,
        due_date=None,
    ):
        ticket = Ticket(
            title=title,
            description=description,
            created_by=created_by,
            assigned_to=assigned_to,
            status=status,
            priority=priority,
            department_id=department_id,
            due_date=due_date,
        )

        db_session.add(ticket)
        db_session.commit()
        db_session.refresh(ticket)

        return ticket

    return _make_ticket
