import shutil
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import settings


# A pre-seeded SQLite file shipped with the deployment. It exists so the app
# can run somewhere read-only (a serverless function) without provisioning a
# database server. Writes land in the copy under /tmp and are lost when the
# instance recycles, which is fine for a demo and wrong for production.
DEMO_DATABASE = Path(__file__).resolve().parents[2] / "demo" / "nexora-demo.db"


def _sqlite_path(url: str) -> Path | None:
    if not url.startswith("sqlite"):
        return None

    _, _, location = url.partition("///")

    return Path(location) if location else None


def prepare_database(url: str) -> None:
    """Seed a SQLite target from the bundled demo file when it is missing."""

    target = _sqlite_path(url)

    if target is None or target.exists() or not DEMO_DATABASE.exists():
        return

    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DEMO_DATABASE, target)


def _engine_options(url: str) -> dict:
    if url.startswith("sqlite"):
        # A serverless worker serves requests from several threads against
        # the one file.
        return {"connect_args": {"check_same_thread": False}}

    return {"pool_pre_ping": True}


prepare_database(settings.database_url)


engine = create_engine(
    settings.database_url,
    **_engine_options(settings.database_url),
)


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


Base = declarative_base()


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
