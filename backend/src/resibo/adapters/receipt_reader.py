"""Reading text from a receipt: Amazon Textract on AWS, made-up sample data in local mode."""

import re
import time
import zlib
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import Protocol

from resibo.config import get_settings
from resibo.models import Category


@dataclass(frozen=True)
class ReadResult:
    vendor: str | None
    total: Decimal | None
    purchased_on: date | None
    category: Category


class UnreadableReceipt(Exception):
    """The file itself is the problem, so trying again would not help."""


class ReceiptReader(Protocol):
    def read(self, bucket: str, key: str) -> ReadResult: ...


# Checked in order against the shop name and item names. The person can always correct the guess.
CATEGORY_KEYWORDS: list[tuple[Category, tuple[str, ...]]] = [
    (Category.GROCERIES, ("supermarket", "grocery", "sari-sari", "market", "hypermart")),
    (Category.DINING, ("restaurant", "cafe", "coffee", "grill", "bakery", "kitchen", "pizza")),
    (Category.TRANSPORT, ("taxi", "bus", "fuel", "gasoline", "diesel", "parking", "toll", "fare")),
    (Category.UTILITIES, ("electric", "electricity", "water", "internet", "telecom", "broadband")),
    (Category.HEALTH, ("pharmacy", "drug", "drugstore", "clinic", "hospital", "dental")),
    (Category.SHOPPING, ("department store", "apparel", "hardware", "bookstore", "electronics")),
]


def guess_category(text: str) -> Category:
    text = text.lower()
    for category, keywords in CATEGORY_KEYWORDS:
        if any(re.search(rf"\b{re.escape(word)}s?\b", text) for word in keywords):
            return category
    return Category.OTHER


def parse_amount(text: str | None) -> Decimal | None:
    """Turn "₱1,234.50" or "PHP 1.234,50" into 1234.50."""
    match = re.search(r"\d[\d.,]*", text or "")
    if not match:
        return None
    digits = match.group().rstrip(".,")
    if re.search(r",\d{2}$", digits):  # a comma before the last two digits marks the cents
        digits = digits.replace(".", "").replace(",", ".")
    try:
        amount = Decimal(digits.replace(",", ""))
    except InvalidOperation:
        return None
    return amount.quantize(Decimal("0.01")) if amount < Decimal("1e10") else None


# Philippine receipts usually print month first, so 03/04/2026 is read as March 4.
DATE_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y", "%m-%d-%y",
    "%d/%m/%Y", "%b %d %Y", "%B %d %Y", "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%b-%y",
)  # fmt: skip


def parse_date(text: str | None) -> date | None:
    words = re.sub(r"[,.]", " ", text or "").split()
    # Receipts often print the time after the date, so also try just the first words.
    for candidate in (" ".join(words), " ".join(words[:3]), words[0] if words else ""):
        for date_format in DATE_FORMATS:
            try:
                return datetime.strptime(candidate, date_format).date()
            except ValueError:
                continue
    return None


def parse_expense(response: dict) -> ReadResult:
    """Pick the shop, total and date out of a Textract AnalyzeExpense response."""
    documents = response.get("ExpenseDocuments", [])
    best: dict[str, tuple[float, str]] = {}
    item_names: list[str] = []

    for document in documents:
        for field in document.get("SummaryFields", []):
            value = field.get("ValueDetection", {})
            name, text = field.get("Type", {}).get("Text"), value.get("Text", "").strip()
            confidence = value.get("Confidence", 0.0)
            if name and text and confidence > best.get(name, (-1.0, ""))[0]:
                best[name] = (confidence, text)
        for group in document.get("LineItemGroups", []):
            for item in group.get("LineItems", []):
                for field in item.get("LineItemExpenseFields", []):
                    if field.get("Type", {}).get("Text") == "ITEM":
                        item_names.append(field.get("ValueDetection", {}).get("Text", ""))

    def text_of(*names: str) -> str | None:
        return next((best[name][1] for name in names if name in best), None)

    vendor = text_of("VENDOR_NAME", "NAME")
    vendor = " ".join(vendor.split())[:200] if vendor else None
    total = parse_amount(text_of("TOTAL", "AMOUNT_DUE", "AMOUNT_PAID"))
    if vendor is None and total is None:
        raise UnreadableReceipt("We couldn't find a shop name or a total in this file.")

    return ReadResult(
        vendor=vendor,
        total=total,
        purchased_on=parse_date(text_of("INVOICE_RECEIPT_DATE")),
        category=guess_category(" ".join([vendor or "", *item_names])),
    )


class TextractReader:
    """Amazon Textract, the AWS counterpart of Azure AI Document Intelligence."""

    def __init__(self, region: str):
        import boto3
        from botocore.config import Config

        # Some regions allow one Textract call per second, so wait and retry when told to slow down.
        self.client = boto3.client(
            "textract",
            region_name=region,
            config=Config(retries={"mode": "adaptive", "max_attempts": 8}),
        )

    def read(self, bucket: str, key: str) -> ReadResult:
        errors = self.client.exceptions
        try:
            response = self.client.analyze_expense(
                Document={"S3Object": {"Bucket": bucket, "Name": key}}
            )
        except (errors.UnsupportedDocumentException, errors.BadDocumentException) as error:
            raise UnreadableReceipt(
                "This file can't be read. Use a clear JPG or PNG photo, or a one-page PDF."
            ) from error
        except errors.DocumentTooLargeException as error:
            raise UnreadableReceipt("This file is too large. The limit is 10 MB.") from error
        return parse_expense(response)


class SampleReader:
    """Stands in for Textract on your own computer. It never looks at the file."""

    SAMPLES = [
        ("Aling Rosa Sari-Sari Store", "486.75"),
        ("Bahay Kubo Grill", "1240.00"),
        ("Isla Bus Lines", "215.00"),
        ("Mabuhay Pharmacy", "638.50"),
        ("Silangan Water Services", "912.30"),
        ("Tala Bookstore", "749.00"),
    ]

    def read(self, bucket: str, key: str) -> ReadResult:
        time.sleep(1.5)  # about as long as a real read, so you can watch the status change
        number = zlib.crc32(key.encode())
        vendor, total = self.SAMPLES[number % len(self.SAMPLES)]
        return ReadResult(
            vendor=vendor,
            total=Decimal(total),
            purchased_on=date.today() - timedelta(days=number % min(date.today().day, 10)),
            category=guess_category(vendor),
        )


@lru_cache
def get_reader() -> ReceiptReader:
    settings = get_settings()
    return SampleReader() if settings.is_local else TextractReader(settings.region)
