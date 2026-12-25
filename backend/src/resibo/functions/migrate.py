"""Lambda 5, "migrate". Runs inside the private network and creates or updates the tables.

It is started by start_migration.py during a deployment, never by a visitor.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine, text

from resibo.config import get_settings
from resibo.db import connect_to_rds

MIGRATIONS = Path(__file__).parent.parent.parent / "migrations"


def upgrade_tables(connection: Connection) -> None:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["connection"] = connection
    command.upgrade(config, "head")


def allow_app_user(connection: Connection, user: str) -> None:
    """Create the everyday database user: it can read and write rows, but not change tables."""
    quote = connection.dialect.identifier_preparer.quote
    name = quote(user)
    exists = connection.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": user})
    if not exists:
        connection.execute(text(f"CREATE USER {name}"))
    # rds_iam makes PostgreSQL accept IAM tokens for this user instead of a password.
    connection.execute(text(f"GRANT rds_iam TO {name}"))
    connection.execute(text(f"GRANT USAGE ON SCHEMA public TO {name}"))
    connection.execute(
        text(f"GRANT SELECT, INSERT, UPDATE, DELETE ON receipts, receipt_events TO {name}")
    )
    connection.execute(text(f"GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {name}"))


def handler(event: dict, context: object) -> dict:
    engine = create_engine(
        "postgresql+psycopg://",
        creator=lambda: connect_to_rds(event["username"], event["password"]),
    )
    with engine.begin() as connection:
        upgrade_tables(connection)
        allow_app_user(connection, get_settings().db_user)
    engine.dispose()
    return {"status": "ok"}
