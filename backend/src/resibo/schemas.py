"""The shapes of the data that goes in and out of the API."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from resibo.models import Category, Status

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # the limit for Textract's immediate-answer mode

FILE_EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "application/pdf": "pdf"}


class ReceiptCreate(BaseModel):
    filename: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    content_type: Literal["image/jpeg", "image/png", "application/pdf"]
    size: int = Field(gt=0, le=MAX_UPLOAD_BYTES)


class ReceiptUpdate(BaseModel):
    vendor: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    total: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    purchased_on: date
    category: Category


class ReceiptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    status: Status
    failure_reason: str | None
    vendor: str | None
    total: Decimal | None
    purchased_on: date | None
    category: Category
    created_at: datetime


class ReceiptEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    function: str
    at: datetime


class ReceiptDetail(ReceiptOut):
    file_url: str
    events: list[ReceiptEventOut]


class UploadTarget(BaseModel):
    """Where the browser should send the file, and the signed form fields to send with it."""

    url: str
    fields: dict[str, str]


class ReceiptCreated(BaseModel):
    receipt: ReceiptOut
    upload: UploadTarget


class CategoryTotal(BaseModel):
    category: Category
    total: Decimal


class Summary(BaseModel):
    month: str
    currency: str
    total: Decimal
    receipt_count: int
    by_category: list[CategoryTotal]
