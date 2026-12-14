import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect

from app.db import Base

BACKEND = Path(__file__).resolve().parent.parent


def test_migrations_match_models(tmp_path):
    """`alembic upgrade head` must produce every table the models define."""
    url = f"sqlite:///{tmp_path / 'm.db'}"
    env = {**os.environ, "DATABASE_URL": url}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, check=True)
    tables = set(inspect(create_engine(url)).get_table_names())
    assert set(Base.metadata.tables) <= tables


def test_migrations_work_on_a_pre_alembic_database(tmp_path):
    """Step 1 created users and assignments with create_all. Upgrading must not fail on them."""
    url = f"sqlite:///{tmp_path / 'old.db'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine, tables=[Base.metadata.tables["users"], Base.metadata.tables["assignments"]])
    with engine.begin() as conn:  # Step 1's users table had no daily_minutes column
        conn.exec_driver_sql("ALTER TABLE users DROP COLUMN daily_minutes")
    env = {**os.environ, "DATABASE_URL": url}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, check=True)
    assert set(Base.metadata.tables) <= set(inspect(create_engine(url)).get_table_names())
