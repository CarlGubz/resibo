"""The API, called the way AWS calls it: with an API Gateway event passed to the Lambda handler."""

import json
import uuid
from datetime import date
from decimal import Decimal

import boto3
import pytest
from moto import mock_aws

from resibo import api as api_module
from resibo.adapters.storage import S3Storage
from resibo.functions.api import handler
from resibo.models import Receipt, Status

BUCKET = "test-uploads"


@pytest.fixture(autouse=True)
def aws_mode(monkeypatch):
    """Use S3 and signed-in users, while keeping the test database."""

    class AwsSettings:
        is_local = False
        currency = "PHP"

    with mock_aws():
        boto3.client("s3").create_bucket(
            Bucket=BUCKET,
            CreateBucketConfiguration={"LocationConstraint": "ap-southeast-1"},
        )
        storage = S3Storage(BUCKET, "ap-southeast-1")
        monkeypatch.setattr(api_module, "get_storage", lambda: storage)
        monkeypatch.setattr(api_module, "get_settings", lambda: AwsSettings)
        yield


def call(method, path, body=None, user="ana", query=""):
    authorizer = {"jwt": {"claims": {"sub": user}, "scopes": None}} if user else {}
    event = {
        "version": "2.0",
        "routeKey": f"{method} /api/{{proxy+}}",
        "rawPath": path,
        "rawQueryString": query,
        "headers": {"content-type": "application/json", "host": "api.example.com"},
        "requestContext": {
            "http": {"method": method, "path": path, "sourceIp": "127.0.0.1"},
            "authorizer": authorizer,
        },
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }
    response = handler(event, None)
    return response["statusCode"], json.loads(response["body"]) if response.get("body") else None


def add(db, **values):
    defaults = dict(
        user_id="ana",
        filename="a.jpg",
        storage_key="receipts/ana/a.jpg",
        status=Status.READY,
        vendor="Shop",
        total=Decimal("100"),
        purchased_on=date(2026, 12, 5),
        category="groceries",
    )
    receipt = Receipt(**(defaults | values))
    db.add(receipt)
    db.commit()
    return receipt


NEW = {"filename": "lunch.jpg", "content_type": "image/jpeg", "size": 1000}
EDIT = {"vendor": "Cafe", "total": "99.50", "purchased_on": "2026-12-01", "category": "dining"}


def test_health_needs_no_sign_in():
    assert call("GET", "/api/health", user=None) == (200, {"status": "ok"})


def test_refuses_requests_without_a_signed_in_user():
    assert call("GET", "/api/receipts", user=None, query="month=2026-12")[0] == 401


def test_new_receipt_returns_a_signed_upload_form():
    status, body = call("POST", "/api/receipts", NEW)
    assert status == 201
    assert body["receipt"]["status"] == "reading"
    assert body["upload"]["url"] == f"https://{BUCKET}.s3.ap-southeast-1.amazonaws.com/"
    assert body["upload"]["fields"]["key"] == f"receipts/ana/{body['receipt']['id']}.jpg"
    assert "policy" in body["upload"]["fields"]


@pytest.mark.parametrize(
    "change", [{"content_type": "image/heic"}, {"size": 10 * 1024 * 1024 + 1}, {"filename": "  "}]
)
def test_rejects_files_that_cannot_be_read(change):
    assert call("POST", "/api/receipts", NEW | change)[0] == 422


def test_people_cannot_reach_each_others_receipts(db):
    path = f"/api/receipts/{add(db).id}"
    assert call("GET", path, user="ben")[0] == 404
    assert call("PATCH", path, EDIT, user="ben")[0] == 404
    assert call("DELETE", path, user="ben")[0] == 404
    assert call("GET", "/api/receipts", user="ben", query="month=2026-12") == (200, [])
    assert call("GET", path)[0] == 200


def test_list_shows_the_month_and_anything_undated(db):
    december = add(db, purchased_on=date(2026, 12, 31))
    add(db, purchased_on=date(2027, 1, 1))
    undated = add(db, purchased_on=None, status=Status.READING)
    _, body = call("GET", "/api/receipts", query="month=2026-12")
    assert [item["id"] for item in body] == [str(undated.id), str(december.id)]


def test_bad_month_is_rejected():
    assert call("GET", "/api/receipts", query="month=2026-13")[0] == 422


def test_editing_rescues_a_failed_receipt(db):
    receipt = add(db, status=Status.FAILED, failure_reason="Blurry", vendor=None, total=None)
    status, body = call("PATCH", f"/api/receipts/{receipt.id}", EDIT)
    assert status == 200
    assert (body["status"], body["failure_reason"], body["total"]) == ("ready", None, "99.50")


def test_delete_removes_the_file_and_the_row(db):
    receipt = add(db)
    s3 = boto3.client("s3")
    s3.put_object(Bucket=BUCKET, Key=receipt.storage_key, Body=b"x")
    assert call("DELETE", f"/api/receipts/{receipt.id}")[0] == 204
    assert s3.list_objects_v2(Bucket=BUCKET)["KeyCount"] == 0
    assert call("GET", f"/api/receipts/{receipt.id}")[0] == 404


def test_unknown_receipt_is_404():
    assert call("GET", f"/api/receipts/{uuid.uuid4()}")[0] == 404


def test_summary_adds_up_ready_receipts_only(db):
    add(db, total=Decimal("100.25"))
    add(db, total=Decimal("50.25"))
    add(db, total=Decimal("400"), category="dining")
    add(db, total=Decimal("999"), status=Status.FAILED)
    add(db, total=Decimal("999"), user_id="ben")
    add(db, total=Decimal("999"), purchased_on=date(2026, 11, 30))
    _, body = call("GET", "/api/summary", query="month=2026-12")
    assert (body["total"], body["receipt_count"], body["currency"]) == ("550.50", 3, "PHP")
    assert body["by_category"] == [
        {"category": "dining", "total": "400.00"},
        {"category": "groceries", "total": "150.50"},
    ]
