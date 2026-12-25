"""The results queue: Amazon SQS on AWS, a direct call in local mode."""

import json
from functools import lru_cache
from typing import Protocol

from resibo.config import get_settings


class ResultsQueue(Protocol):
    def send(self, message: dict) -> None: ...


class SqsQueue:
    def __init__(self, url: str, region: str):
        import boto3

        self.url = url
        self.client = boto3.client("sqs", region_name=region)

    def send(self, message: dict) -> None:
        self.client.send_message(QueueUrl=self.url, MessageBody=json.dumps(message))


class LocalQueue:
    """Hands the message to the save function in the same shape SQS would use."""

    def send(self, message: dict) -> None:
        from resibo.functions import save_receipt

        event = {"Records": [{"messageId": "local", "body": json.dumps(message)}]}
        outcome = save_receipt.handler(event, None)
        if outcome["batchItemFailures"]:
            raise RuntimeError("The local save function failed. See the log above.")


@lru_cache
def get_queue() -> ResultsQueue:
    settings = get_settings()
    return (
        LocalQueue() if settings.is_local else SqsQueue(settings.results_queue_url, settings.region)
    )
