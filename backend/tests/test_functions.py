"""The event-driven functions, called with the events AWS sends."""

import json
import uuid
from datetime import date, timedelta
from decimal import Decimal

import boto3
import pytest
from moto import mock_aws
from sqlalchemy import text

from resibo.adapters.queue import SqsQueue
from resibo.adapters.receipt_reader import ReadResult, UnreadableReceipt
from resibo.db import get_engine
from resibo.functions import clean_up, migrate, read_receipt, save_receipt, start_migration
from resibo.models import Category, Receipt, Status, utc_now


def add_reading(db, **values):
    receipt = Receipt(user_id="ana", filename="a.jpg", storage_key="k", **values)
    db.add(receipt)
    db.commit()
    return receipt


def sqs_event(*bodies):
    return {
        "Records": [{"messageId": f"m{i}", "body": json.dumps(b)} for i, b in enumerate(bodies)]
    }


def result_for(receipt_id, **changes):
    return {
        "receipt_id": str(receipt_id),
        "read_at": utc_now().isoformat(),
        "vendor": "Cafe",
        "total": "120.00",
        "purchased_on": "2026-12-05",
        "category": "dining",
    } | changes


class TestReadReceipt:
    @pytest.fixture
    def run(self, monkeypatch):
        """Send an S3 event through read_receipt and return what lands in a (fake) SQS queue."""

        def _run(outcome, key="receipts/ana%2B1/abc.jpg"):
            class Reader:
                def read(self, bucket, key):
                    self.seen = (bucket, key)
                    if isinstance(outcome, Exception):
                        raise outcome
                    return outcome

            reader = Reader()
            with mock_aws():
                sqs = boto3.client("sqs")
                url = sqs.create_queue(QueueName="results")["QueueUrl"]
                monkeypatch.setattr(read_receipt, "get_reader", lambda: reader)
                monkeypatch.setattr(
                    read_receipt, "get_queue", lambda: SqsQueue(url, "ap-southeast-1")
                )
                s3 = {"bucket": {"name": "up"}, "object": {"key": key}}
                read_receipt.handler({"Records": [{"s3": s3}]}, None)
                messages = sqs.receive_message(QueueUrl=url).get("Messages", [])
            return reader.seen, [json.loads(m["Body"]) for m in messages]

        return _run

    def test_sends_the_result_to_the_queue(self, run):
        read = ReadResult("Cafe", Decimal("120.00"), date(2026, 12, 5), Category.DINING)
        seen, [message] = run(read)
        assert seen == ("up", "receipts/ana+1/abc.jpg")
        assert message["receipt_id"] == "abc"
        assert (message["total"], message["purchased_on"]) == ("120.00", "2026-12-05")

    def test_an_unreadable_file_is_reported_not_retried(self, run):
        _, [message] = run(UnreadableReceipt("Too blurry"))
        assert message["failure_reason"] == "Too blurry"

    def test_other_errors_are_raised_so_lambda_retries(self, run):
        with pytest.raises(ConnectionError):
            run(ConnectionError("network"))


class TestSaveReceipt:
    def test_saves_the_details_and_the_timeline(self, db):
        receipt = add_reading(db)
        assert save_receipt.handler(sqs_event(result_for(receipt.id)), None) == {
            "batchItemFailures": []
        }
        db.refresh(receipt)
        assert (receipt.status, receipt.vendor, receipt.total) == ("ready", "Cafe", Decimal("120"))
        assert [event.function for event in receipt.events] == ["read_receipt", "save_receipt"]

    def test_the_same_message_twice_changes_nothing(self, db):
        receipt = add_reading(db)
        event = sqs_event(result_for(receipt.id))
        save_receipt.handler(event, None)
        save_receipt.handler(event, None)
        db.refresh(receipt)
        assert len(receipt.events) == 2

    def test_never_overwrites_what_the_person_typed(self, db):
        receipt = add_reading(db, status=Status.READY, vendor="Typed by hand")
        save_receipt.handler(sqs_event(result_for(receipt.id)), None)
        db.refresh(receipt)
        assert receipt.vendor == "Typed by hand"

    def test_records_why_a_file_could_not_be_read(self, db):
        receipt = add_reading(db)
        message = {
            "receipt_id": str(receipt.id),
            "read_at": utc_now().isoformat(),
            "failure_reason": "Too blurry",
        }
        save_receipt.handler(sqs_event(message), None)
        db.refresh(receipt)
        assert (receipt.status, receipt.failure_reason) == ("failed", "Too blurry")

    def test_one_bad_message_does_not_block_the_others(self, db):
        receipt = add_reading(db)
        outcome = save_receipt.handler(sqs_event({"broken": 1}, result_for(receipt.id)), None)
        assert outcome == {"batchItemFailures": [{"itemIdentifier": "m0"}]}
        db.refresh(receipt)
        assert receipt.status == "ready"

    def test_a_deleted_receipt_is_ignored(self):
        outcome = save_receipt.handler(sqs_event(result_for(uuid.uuid4())), None)
        assert outcome == {"batchItemFailures": []}


def test_clean_up_only_touches_old_unfinished_receipts(db):
    old = add_reading(db, created_at=utc_now() - timedelta(hours=2))
    new = add_reading(db)
    assert clean_up.handler({}, None) == {"marked_failed": 1}
    db.refresh(old)
    db.refresh(new)
    assert (old.status, new.status) == ("failed", "reading")


def test_migrate_creates_a_limited_database_user(monkeypatch):
    """Runs the real migrate handler. Only the encrypted RDS connection is swapped out."""
    import psycopg

    url = get_engine().url
    connect = dict(host=url.host, port=url.port, dbname=url.database)
    monkeypatch.setattr(
        migrate,
        "connect_to_rds",
        lambda user, pw: psycopg.connect(**connect, user=user, password=pw),
    )
    with get_engine().begin() as connection:
        if not connection.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = 'rds_iam'")):
            connection.execute(text("CREATE ROLE rds_iam"))  # RDS provides this role itself

    login = {"username": url.username, "password": url.password}
    assert migrate.handler(login, None) == {"status": "ok"}
    assert migrate.handler(login, None) == {"status": "ok"}  # safe on every deployment

    with get_engine().connect() as connection:
        connection.execute(text("SET ROLE resibo_app"))
        assert connection.scalar(text("SELECT count(*) FROM receipts")) == 0
        with pytest.raises(Exception, match="must be owner"):
            connection.execute(text("DROP TABLE receipts"))


def test_start_migration_passes_the_login_along(monkeypatch):
    sent = {}
    real_client = boto3.client

    class FakeLambda:
        def invoke(self, **kwargs):
            sent.update(kwargs)
            return {"StatusCode": 200} | failure

    failure = {}
    monkeypatch.setattr(
        boto3, "client", lambda name: FakeLambda() if name == "lambda" else real_client(name)
    )
    with mock_aws():
        login = {"username": "admin", "password": "s3cret"}
        secret = real_client("secretsmanager").create_secret(
            Name="db", SecretString=json.dumps(login)
        )
        monkeypatch.setenv("DB_SECRET_ARN", secret["ARN"])
        monkeypatch.setenv("MIGRATE_FUNCTION", "resibo-migrate")
        assert start_migration.handler({}, None) == {"status": "ok"}
        assert sent["FunctionName"] == "resibo-migrate"
        assert json.loads(sent["Payload"]) == login

        failure["FunctionError"] = "Unhandled"
        with pytest.raises(RuntimeError):
            start_migration.handler({}, None)
