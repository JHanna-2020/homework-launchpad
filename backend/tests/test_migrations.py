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
    inspector = inspect(create_engine(url))
    assert set(Base.metadata.tables) <= set(inspector.get_table_names())
    for name, table in Base.metadata.tables.items():  # columns too, not just tables
        assert {c.name for c in table.columns} == {c["name"] for c in inspector.get_columns(name)}, name


STEP_1_SCHEMA = """
CREATE TABLE users (
    id INTEGER NOT NULL PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at DATETIME NOT NULL
);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE TABLE assignments (
    id INTEGER NOT NULL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    title VARCHAR(200) NOT NULL,
    course VARCHAR(100) NOT NULL,
    notes TEXT NOT NULL,
    due_at DATETIME,
    done BOOLEAN NOT NULL,
    created_at DATETIME NOT NULL
);
CREATE INDEX ix_assignments_user_id ON assignments (user_id);
INSERT INTO users VALUES (1, 'old@example.com', 'x', '2026-12-01 00:00:00');
INSERT INTO assignments VALUES (1, 1, 'Old essay', '', '', NULL, 0, '2026-12-01 00:00:00');
"""


def test_migrations_work_on_a_pre_alembic_database(tmp_path):
    """The Step 1 app created exactly this schema with create_all. Upgrading must keep its data."""
    url = f"sqlite:///{tmp_path / 'old.db'}"
    engine = create_engine(url)
    with engine.begin() as conn:
        for statement in STEP_1_SCHEMA.split(";"):
            if statement.strip():
                conn.exec_driver_sql(statement)
    env = {**os.environ, "DATABASE_URL": url}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, check=True)
    assert set(Base.metadata.tables) <= set(inspect(create_engine(url)).get_table_names())
    with create_engine(url).connect() as conn:
        assert conn.exec_driver_sql("SELECT title FROM assignments").scalar() == "Old essay"
        assert conn.exec_driver_sql("SELECT daily_minutes FROM users").scalar() == 90
