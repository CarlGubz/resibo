"""Settings, read from environment variables.

Lambda gets these from infra/template.yaml (Azure calls the same idea "application settings").
"""

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    is_local: bool
    region: str
    currency: str
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    upload_bucket: str
    results_queue_url: str
    local_database_url: str
    local_files_dir: Path
    local_api_url: str


@lru_cache
def get_settings() -> Settings:
    env = os.environ.get
    return Settings(
        # Local mode has no sign-in, so it must be switched on by name.
        is_local=env("RESIBO_ENV") == "local",
        region=env("AWS_REGION", "ap-southeast-1"),
        currency=env("CURRENCY", "PHP"),
        db_host=env("DB_HOST", ""),
        db_port=int(env("DB_PORT", "5432")),
        db_name=env("DB_NAME", "resibo"),
        db_user=env("DB_USER", "resibo_app"),
        upload_bucket=env("UPLOAD_BUCKET", ""),
        results_queue_url=env("RESULTS_QUEUE_URL", ""),
        local_database_url=env(
            "LOCAL_DATABASE_URL", "postgresql+psycopg://resibo:resibo@localhost:5432/resibo"
        ),
        local_files_dir=Path(env("LOCAL_FILES_DIR", "local-uploads")),
        local_api_url=env("LOCAL_API_URL", "http://localhost:8000"),
    )
