"""PostgreSQL connections.

On AWS there is no stored password. The function signs a login token with its own IAM role, and
the token lasts 15 minutes. Azure does this with a managed identity and an Entra token.
"""

from functools import lru_cache
from pathlib import Path

import psycopg
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from resibo.config import get_settings

# scripts/deploy.sh downloads this file so we can check we are really talking to our database.
RDS_CERTIFICATES = Path(__file__).parent.parent / "certs" / "rds-global-bundle.pem"


def connect_to_rds(user: str, password: str) -> psycopg.Connection:
    settings = get_settings()
    return psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=user,
        password=password,
        sslmode="verify-full",
        sslrootcert=str(RDS_CERTIFICATES),
        connect_timeout=5,
    )


def _connect_with_iam_token() -> psycopg.Connection:
    import boto3

    settings = get_settings()
    # This signs the token inside the function. It makes no network call, which matters because
    # functions in our private network have no route to the internet.
    token = boto3.client("rds", region_name=settings.region).generate_db_auth_token(
        DBHostname=settings.db_host, Port=settings.db_port, DBUsername=settings.db_user
    )
    return connect_to_rds(settings.db_user, token)


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    if settings.is_local:
        return create_engine(settings.local_database_url, pool_pre_ping=True)
    # A Lambda environment handles one event at a time, so it needs exactly one connection.
    # The cached engine survives between events, so warm calls skip the connection cost.
    return create_engine(
        "postgresql+psycopg://",
        creator=_connect_with_iam_token,
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=True,
    )


def new_session() -> Session:
    return Session(get_engine(), expire_on_commit=False)
