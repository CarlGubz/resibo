"""The whole journey in local mode: reserve, upload, read, save, view."""

import importlib

import pytest
from fastapi.testclient import TestClient

from resibo.adapters import receipt_reader, storage
from resibo.config import get_settings


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCAL_FILES_DIR", str(tmp_path / "files"))
    monkeypatch.setattr(receipt_reader.time, "sleep", lambda seconds: None)
    get_settings.cache_clear()
    storage.get_storage.cache_clear()
    local = importlib.import_module("resibo.local")
    yield TestClient(local.app)
    get_settings.cache_clear()
    storage.get_storage.cache_clear()


def test_upload_to_saved(client):
    new = {"filename": "a.png", "content_type": "image/png", "size": 4}
    created = client.post("/api/receipts", json=new).json()
    upload = created["upload"]
    path = upload["url"].removeprefix("http://localhost:8000")
    sent = client.post(path, data=upload["fields"], files={"file": b"\x89PNG"})
    assert sent.status_code == 204

    detail = client.get(f"/api/receipts/{created['receipt']['id']}").json()
    assert detail["status"] == "ready"
    assert [e["function"] for e in detail["events"]] == ["api", "read_receipt", "save_receipt"]
    file_path = detail["file_url"].removeprefix("http://localhost:8000")
    assert client.get(file_path).content == b"\x89PNG"


def test_uploads_cannot_escape_the_folder(client):
    sent = client.post("/local/uploads", data={"key": "../../evil"}, files={"file": b"x"})
    assert sent.status_code == 400
