"""Command line tools for operating Nexora.

Usage:
    python -m app.cli init-db
    python -m app.cli create-admin <email>
    python -m app.cli list-users
    python -m app.cli seed-automation
    python -m app.cli seed-demo-data [days]
    python -m app.cli build-demo-db
"""

import getpass
import sys

from app.core.database import SessionLocal
from app.core.roles import Role
from app.core.security import hash_password
from app.repositories.user_repository import (
    create_user,
    get_user_by_email,
    get_users,
    set_user_role,
)


def create_admin(email: str) -> int:
    db = SessionLocal()

    try:
        user = get_user_by_email(db, email)

        if user is not None:
            if user.role == Role.ADMIN.value:
                print(f"{email} is already an admin.")
                return 0

            set_user_role(db, user, Role.ADMIN.value)
            print(f"Promoted {email} to admin.")
            return 0

        name = input("Full name: ").strip()
        password = getpass.getpass("Password: ")

        if len(password) < 8:
            print("Password must be at least 8 characters.", file=sys.stderr)
            return 1

        if password != getpass.getpass("Confirm password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 1

        user = create_user(
            db,
            email=email,
            name=name,
            password_hash=hash_password(password),
        )

        set_user_role(db, user, Role.ADMIN.value)
        print(f"Created admin account {email}.")
        return 0
    finally:
        db.close()


def init_db() -> int:
    """Create any missing tables.

    Table creation used to run on import, which is wrong for serverless
    deployments where every cold start would repeat it. It is an explicit
    step now.
    """

    from app.core.database import Base, engine
    import app.main  # noqa: F401  (imports every model so metadata is complete)

    Base.metadata.create_all(bind=engine)

    print("Schema is up to date.")

    return 0


# Shared by every demo account. The demo database is public by design; it
# holds no real data and is rebuilt from this command.
DEMO_PASSWORD = "nexora-demo-2026"


SEED_DEPARTMENTS = [
    ("Finance", "Billing, payments and refunds"),
    ("Engineering", "Product and infrastructure"),
    ("IT Support", "Hardware, access and accounts"),
]

SEED_CATEGORIES = [
    ("Payments", "Charges, refunds and invoices"),
    ("Access", "Accounts, passwords and permissions"),
    ("Hardware", "Devices and peripherals"),
    ("Outage", "Something is down"),
]

SEED_RULES = [
    (
        "Duplicate charges to Finance",
        "charged twice,double charge,duplicate charge,charged two times",
        "Payments",
        "Finance",
        "high",
        10,
    ),
    (
        "Refunds to Finance",
        "refund,chargeback,invoice,billing",
        "Payments",
        "Finance",
        "medium",
        20,
    ),
    (
        "Outages to Engineering",
        "outage,is down,cannot access the site,500 error,downtime",
        "Outage",
        "Engineering",
        "urgent",
        30,
    ),
    (
        "Access requests to IT Support",
        "password,locked out,vpn,cannot log in,access request",
        "Access",
        "IT Support",
        "medium",
        40,
    ),
    (
        "Hardware to IT Support",
        "laptop,printer,monitor,keyboard,headset",
        "Hardware",
        "IT Support",
        "low",
        50,
    ),
]


def seed_automation() -> int:
    """Create the example departments, categories and routing rules."""

    from app.models.category import Category
    from app.models.department import Department
    from app.models.rule import RoutingRule
    from app.repositories.department_repository import get_department_by_name

    db = SessionLocal()

    try:
        for name, description in SEED_DEPARTMENTS:
            if get_department_by_name(db, name) is None:
                db.add(Department(name=name, description=description))
                print(f"department: {name}")

        for name, description in SEED_CATEGORIES:
            exists = db.query(Category).filter(Category.name == name).first()

            if exists is None:
                db.add(Category(name=name, description=description))
                print(f"category:   {name}")

        db.commit()

        departments = {d.name: d.id for d in db.query(Department).all()}
        categories = {c.name: c.id for c in db.query(Category).all()}

        for name, keywords, category, department, priority, position in SEED_RULES:
            exists = (
                db.query(RoutingRule)
                .filter(RoutingRule.name == name)
                .first()
            )

            if exists is not None:
                continue

            db.add(
                RoutingRule(
                    name=name,
                    keywords=keywords,
                    category_id=categories.get(category),
                    department_id=departments.get(department),
                    priority=priority,
                    position=position,
                )
            )

            print(f"rule:       {name}")

        db.commit()

        print()
        print("Seeded. Assign agents to a department to enable auto-assignment:")
        print("  UPDATE users SET department_id = <id> WHERE email = '<agent email>';")

        return 0
    finally:
        db.close()


DEMO_TEMPLATES = [
    ("Payments", "Finance", "high", [
        "Customer has been charged twice for order {n}",
        "Duplicate charge on invoice {n}",
        "Refund not received for order {n}",
        "Billing statement shows an unexpected charge",
    ]),
    ("Access", "IT Support", "medium", [
        "Cannot log in to the portal",
        "Password reset link has expired",
        "VPN access request for contractor {n}",
        "Locked out after too many attempts",
    ]),
    ("Hardware", "IT Support", "low", [
        "Printer on floor {n} is jammed",
        "Laptop battery is swollen",
        "Monitor flickers when docked",
        "Replacement keyboard needed",
    ]),
    ("Outage", "Engineering", "urgent", [
        "Checkout page returns a 500 error",
        "The customer portal is down",
        "API latency has spiked for all customers",
    ]),
]


def seed_demo_data(days: int = 90) -> int:
    """Generate a realistic ticket history so analytics has something to read.

    Weekday seasonality, a planted payments spike in the last few days, and
    resolution times that vary by priority.
    """

    import random
    from datetime import datetime, timedelta

    from app.models.category import Category
    from app.models.department import Department
    from app.models.ticket import Ticket
    from app.models.user import User

    random.seed(20260828)

    db = SessionLocal()

    try:
        categories = {c.name: c.id for c in db.query(Category).all()}
        departments = {d.name: d.id for d in db.query(Department).all()}

        if not categories or not departments:
            print(
                "Run 'seed-automation' first so categories and departments exist.",
                file=sys.stderr,
            )
            return 1

        requesters = db.query(User).all()

        if not requesters:
            print("No users exist; register an account first.", file=sys.stderr)
            return 1

        agents = [u for u in requesters if u.role in {"agent", "manager"}]

        now = datetime.utcnow().replace(hour=9, minute=0, second=0, microsecond=0)
        created = 0

        for day_offset in range(days, 0, -1):
            day = now - timedelta(days=day_offset)

            # Weekdays are busier than weekends.
            base = 6 if day.weekday() < 5 else 2
            volume = max(0, int(random.gauss(base, 1.5)))

            for _ in range(volume):
                category, department, priority, titles = random.choice(
                    DEMO_TEMPLATES
                )

                created_at = day + timedelta(
                    hours=random.randint(0, 9),
                    minutes=random.randint(0, 59),
                )

                ticket = Ticket(
                    title=random.choice(titles).format(n=random.randint(1, 400)),
                    description=(
                        "Reported by a customer. Details captured from the "
                        "original message for the support team to review."
                    ),
                    status="open",
                    priority=priority,
                    category_id=categories.get(category),
                    department_id=departments.get(department),
                    created_by=random.choice(requesters).id,
                    created_at=created_at,
                    updated_at=created_at,
                )

                # Most tickets get resolved; urgent ones fastest.
                if random.random() < 0.8:
                    hours = {
                        "urgent": random.uniform(0.5, 6),
                        "high": random.uniform(2, 30),
                        "medium": random.uniform(6, 72),
                        "low": random.uniform(24, 160),
                    }[priority]

                    ticket.status = "resolved"
                    ticket.resolved_at = created_at + timedelta(hours=hours)

                    if agents:
                        ticket.assigned_to = random.choice(agents).id

                db.add(ticket)
                created += 1

        # A deliberate payments surge over the last two days, so the anomaly
        # detector has something real to find.
        for day_offset in [1, 0]:
            day = now - timedelta(days=day_offset)

            for _ in range(random.randint(18, 24)):
                created_at = day + timedelta(
                    hours=random.randint(0, 9),
                    minutes=random.randint(0, 59),
                )

                db.add(
                    Ticket(
                        title="Customer has been charged twice",
                        description=(
                            "Duplicate payment taken during checkout. "
                            "Customer is requesting an immediate refund."
                        ),
                        status="open",
                        priority="high",
                        category_id=categories.get("Payments"),
                        department_id=departments.get("Finance"),
                        created_by=random.choice(requesters).id,
                        created_at=created_at,
                        updated_at=created_at,
                    )
                )
                created += 1

        db.commit()

        print(f"Created {created} demo tickets across {days} days.")
        print("A payments spike was planted in the last two days;")
        print("GET /analytics/anomalies should report it.")

        return 0
    finally:
        db.close()


def build_demo_db() -> int:
    """Build the bundled SQLite demo database from scratch.

    Produces demo/nexora-demo.db containing the schema, one account per role
    and a seeded ticket history, so a deployment with no database server
    still has something real to sign in to.
    """

    from pathlib import Path

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    import app.main  # noqa: F401  (imports every model onto the metadata)
    from app.core.database import Base
    from app.core.roles import Role
    from app.core.security import hash_password
    from app.models.user import User

    target = Path(__file__).resolve().parents[1] / "demo" / "nexora-demo.db"
    target.parent.mkdir(parents=True, exist_ok=True)

    if target.exists():
        target.unlink()

    # A second engine against the demo file. The application's own engine and
    # model registry are left untouched.
    demo_engine = create_engine(
        f"sqlite:///{target.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(bind=demo_engine)

    demo_sessions = sessionmaker(
        autocommit=False, autoflush=False, bind=demo_engine
    )

    accounts = [
        ("admin@nexora.test", "Ada Admin", Role.ADMIN),
        ("manager@nexora.test", "Morgan Manager", Role.MANAGER),
        ("agent@nexora.test", "Alex Agent", Role.AGENT),
        ("user@nexora.test", "Uma User", Role.USER),
    ]

    session = demo_sessions()

    try:
        for email, name, role in accounts:
            session.add(
                User(
                    email=email,
                    name=name,
                    password_hash=hash_password(DEMO_PASSWORD),
                    role=role.value,
                )
            )

        session.commit()
    finally:
        session.close()

    # Point the seeders at the demo file, then put things back.
    global SessionLocal
    previous = SessionLocal
    SessionLocal = demo_sessions

    try:
        seed_automation()
        seed_demo_data(90)

        # Put every agent in a department so auto-assignment has somewhere
        # to send work.
        from app.models.department import Department

        session = demo_sessions()

        try:
            first = session.query(Department).order_by(Department.id).first()

            if first is not None:
                for user in session.query(User).all():
                    if user.role in {Role.AGENT.value, Role.MANAGER.value}:
                        user.department_id = first.id

                session.commit()
        finally:
            session.close()
    finally:
        SessionLocal = previous

    size = target.stat().st_size / 1024

    print()
    print(f"Built {target} ({size:.0f} KB)")
    print(f"Accounts: {', '.join(email for email, _, _ in accounts)}")
    print(f"Password: {DEMO_PASSWORD}")

    return 0


def list_users() -> int:
    db = SessionLocal()

    try:
        for user in get_users(db):
            print(f"{user.id:>4}  {user.role:<8}  {user.email}")

        return 0
    finally:
        db.close()


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 1

    command = argv[1]

    if command == "init-db":
        return init_db()

    if command == "create-admin":
        if len(argv) < 3:
            print("Usage: python -m app.cli create-admin <email>", file=sys.stderr)
            return 1

        return create_admin(argv[2])

    if command == "list-users":
        return list_users()

    if command == "seed-automation":
        return seed_automation()

    if command == "build-demo-db":
        return build_demo_db()

    if command == "seed-demo-data":
        days = int(argv[2]) if len(argv) > 2 else 90
        return seed_demo_data(days)

    print(f"Unknown command: {command}", file=sys.stderr)
    print(__doc__, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
