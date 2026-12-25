"""Tests run against a real PostgreSQL database (default: resibo_test on localhost).

AWS services are imitated by moto, so no AWS account is needed and nothing is billed.
"""

import os

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://resibo:resibo@localhost:5432/resibo_test"
)
os.environ.update(
    RESIBO_ENV="local",
    LOCAL_DATABASE_URL=TEST_DATABASE_URL,
    AWS_REGION="ap-southeast-1",
    AWS_DEFAULT_REGION="ap-southeast-1",
    AWS_ACCESS_KEY_ID="testing",
    AWS_SECRET_ACCESS_KEY="testing",
)

import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from resibo.db import get_engine, new_session  # noqa: E402
from resibo.functions.migrate import upgrade_tables  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def tables():
    with get_engine().begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
        upgrade_tables(connection)


@pytest.fixture(autouse=True)
def empty_tables(tables):
    with get_engine().begin() as connection:
        connection.execute(text("TRUNCATE receipts CASCADE"))


@pytest.fixture
def db():
    with new_session() as session:
        yield session
