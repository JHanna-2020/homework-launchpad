import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker



def normalize_database_url(url: str) -> str:
    """Accept the URL exactly as Supabase/Neon/Render show it.

    They hand out `postgres://` or `postgresql://`, which SQLAlchemy would send to the old psycopg2
    driver. This app ships psycopg 3, so say so. Surrounding whitespace from copy-paste is dropped.
    """
    url = url.strip()
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL", "sqlite:///./dev.db"))

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
# pre_ping: a pooler or the free tier may have dropped an idle connection; reconnect instead of erroring.
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
