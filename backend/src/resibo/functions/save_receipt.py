"""Lambda 3, "save_receipt". Trigger: messages in the SQS results queue.

Azure counterpart: a Service Bus or Storage Queue trigger.

SQS can deliver the same message twice, so running this again must do no harm.
"""

import json
import logging
import uuid
from datetime import date, datetime
from decimal import Decimal

from resibo.db import new_session
from resibo.models import Receipt, Status

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def save(message: dict) -> None:
    with new_session() as db:
        receipt = db.get(Receipt, uuid.UUID(message["receipt_id"]), with_for_update=True)
        if receipt is None:
            logger.info("Receipt %s was deleted, nothing to save", message["receipt_id"])
            return
        if receipt.status == Status.READY:
            # A repeat delivery, or the person already typed the details in. Keep what is there.
            logger.info("Receipt %s is already saved", receipt.id)
            return

        receipt.record("read_receipt", at=datetime.fromisoformat(message["read_at"]))
        if reason := message.get("failure_reason"):
            receipt.status = Status.FAILED
            receipt.failure_reason = reason
        else:
            total, bought = message["total"], message["purchased_on"]
            receipt.vendor = message["vendor"]
            receipt.total = Decimal(total) if total is not None else None
            receipt.purchased_on = date.fromisoformat(bought) if bought else None
            receipt.category = message["category"]
            receipt.status = Status.READY
            receipt.failure_reason = None
        receipt.record("save_receipt")
        db.commit()


def handler(event: dict, context: object) -> dict:
    """Report only the messages that failed, so SQS retries those and not the whole batch."""
    failures = []
    for record in event["Records"]:
        try:
            save(json.loads(record["body"]))
        except Exception:
            logger.exception("Could not save message %s", record["messageId"])
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}
