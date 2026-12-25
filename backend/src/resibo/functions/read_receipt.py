"""Lambda 2, "read_receipt". Trigger: a new file in the S3 upload bucket.

Azure counterpart: a Blob trigger with a queue output binding.

This function runs OUTSIDE the private network because it calls two AWS services over their public
addresses. It cannot reach the database, so it hands its result to a queue.
"""

import logging
from pathlib import PurePosixPath
from urllib.parse import unquote_plus

from resibo.adapters.queue import get_queue
from resibo.adapters.receipt_reader import UnreadableReceipt, get_reader
from resibo.models import utc_now

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def handler(event: dict, context: object) -> None:
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])  # S3 URL-encodes keys in its events
        receipt_id = PurePosixPath(key).stem

        # Any other error is raised on purpose: Lambda then runs this event again, twice at most,
        # and after that sends it to the failed-events queue.
        try:
            result = get_reader().read(bucket, key)
            message = {
                "vendor": result.vendor,
                "total": str(result.total) if result.total is not None else None,
                "purchased_on": result.purchased_on.isoformat() if result.purchased_on else None,
                "category": result.category,
            }
        except UnreadableReceipt as error:
            message = {"failure_reason": str(error)}

        get_queue().send({"receipt_id": receipt_id, "read_at": utc_now().isoformat(), **message})
        logger.info("Read receipt %s: %s", receipt_id, "failure_reason" not in message)
