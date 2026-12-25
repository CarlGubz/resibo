"""Local mode: the same API and the same Lambda handlers, with stand-ins for the AWS services.

When a file arrives, this calls the real read_receipt handler with the same event S3 would send.
Run it from backend/src with:  uvicorn resibo.local:app --reload
"""

import os
from typing import Annotated
from urllib.parse import quote_plus

os.environ.setdefault("RESIBO_ENV", "local")

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402

from resibo.adapters.storage import get_storage  # noqa: E402
from resibo.api import router  # noqa: E402
from resibo.db import get_engine  # noqa: E402
from resibo.functions import read_receipt  # noqa: E402
from resibo.functions.migrate import upgrade_tables  # noqa: E402
from resibo.schemas import MAX_UPLOAD_BYTES  # noqa: E402

with get_engine().begin() as connection:
    upgrade_tables(connection)

app = FastAPI(title="Resibo API (local mode)")
app.include_router(router)
# On AWS, API Gateway does this job.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def path_for(key: str):
    try:
        return get_storage().path_for(key)
    except ValueError as error:
        raise HTTPException(400, "Bad key") from error


@app.post("/local/uploads", status_code=204)
def receive_upload(
    key: Annotated[str, Form()], file: Annotated[UploadFile, File()], background: BackgroundTasks
) -> None:
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "This file is too large.")
    path = path_for(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    s3_event = {
        "Records": [{"s3": {"bucket": {"name": "local"}, "object": {"key": quote_plus(key)}}}]
    }
    background.add_task(read_receipt.handler, s3_event, None)


@app.get("/local/files/{key:path}")
def serve_file(key: str) -> FileResponse:
    path = path_for(key)
    if not path.is_file():
        raise HTTPException(404, "No such file")
    return FileResponse(path)
