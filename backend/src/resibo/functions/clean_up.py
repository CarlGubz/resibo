"""Lambda 4, "clean_up". Trigger: a nightly schedule, from EventBridge Scheduler.

Azure counterpart: a Timer trigger.

If someone closes the browser halfway through an upload, no file arrives and nothing else will
ever update that receipt. This marks it as failed so it does not say "Reading" forever.
"""

import logging
from datetime import timedelta

from sqlalchemy import select

from resibo.db import new_session
from resibo.models import Receipt, Status, utc_now

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

GIVE_UP_AFTER = timedelta(hours=1)


def handler(event: dict, context: object) -> dict:
    with new_session() as db:
        stuck = db.scalars(
            select(Receipt).where(
                Receipt.status == Status.READING, Receipt.created_at < utc_now() - GIVE_UP_AFTER
            )
        ).all()
        for receipt in stuck:
            receipt.status = Status.FAILED
            receipt.failure_reason = "The upload didn't finish. Type the details in, or try again."
            receipt.record("clean_up")
        db.commit()
    logger.info("Marked %d stuck receipts as failed", len(stuck))
    return {"marked_failed": len(stuck)}
