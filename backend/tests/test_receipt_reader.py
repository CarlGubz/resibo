"""Turning Textract's answer into a shop, a total and a date."""

from datetime import date
from decimal import Decimal

import pytest
from botocore.stub import Stubber

from resibo.adapters.receipt_reader import (
    TextractReader,
    UnreadableReceipt,
    guess_category,
    parse_amount,
    parse_date,
    parse_expense,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("₱1,234.50", "1234.50"),
        ("PHP 486.75", "486.75"),
        ("1.234,50", "1234.50"),
        ("1,234", "1234.00"),
        ("TOTAL 99", "99.00"),
        ("n/a", None),
        (None, None),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == (Decimal(expected) if expected else None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-12-05", date(2026, 12, 5)),
        ("12/05/2026", date(2026, 12, 5)),
        ("12/05/26 14:33", date(2026, 12, 5)),
        ("25/12/2026", date(2026, 12, 25)),
        ("Dec. 5, 2026", date(2026, 12, 5)),
        ("5 December 2026 2:33 PM", date(2026, 12, 5)),
        ("yesterday", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


def test_guess_category_matches_whole_words():
    assert guess_category("Corner COFFEE House") == "dining"
    assert guess_category("Business Center") == "other"  # contains "bus", but not as a word


def field(name, text, confidence=99.0):
    return {"Type": {"Text": name}, "ValueDetection": {"Text": text, "Confidence": confidence}}


def expense(*fields, items=()):
    lines = [{"LineItemExpenseFields": [field("ITEM", item)]} for item in items]
    return {
        "ExpenseDocuments": [
            {"SummaryFields": list(fields), "LineItemGroups": [{"LineItems": lines}]}
        ]
    }


def test_parse_expense_prefers_the_most_confident_value():
    result = parse_expense(
        expense(
            field("VENDOR_NAME", "Island\nMart"),
            field("TOTAL", "₱10.00", 40),
            field("TOTAL", "₱100.00", 95),
            field("INVOICE_RECEIPT_DATE", "12/05/2026"),
            items=["Diesel 5L"],
        )
    )
    assert result.vendor == "Island Mart"
    assert result.total == Decimal("100.00")
    assert result.purchased_on == date(2026, 12, 5)
    assert result.category == "transport"


def test_a_photo_of_something_else_is_unreadable():
    with pytest.raises(UnreadableReceipt):
        parse_expense({"ExpenseDocuments": []})


def test_textract_is_called_with_the_s3_location():
    reader = TextractReader("ap-southeast-1")
    with Stubber(reader.client) as stub:
        stub.add_response(
            "analyze_expense",
            expense(field("VENDOR_NAME", "Shop"), field("TOTAL", "5.00")),
            {"Document": {"S3Object": {"Bucket": "uploads", "Name": "k"}}},
        )
        assert reader.read("uploads", "k").total == Decimal("5.00")

        stub.add_client_error("analyze_expense", "UnsupportedDocumentException")
        with pytest.raises(UnreadableReceipt, match="one-page PDF"):
            reader.read("uploads", "k")
