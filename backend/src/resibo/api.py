"""The web API, written with FastAPI. Every route works only on the signed-in person's receipts."""

import re
import uuid
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from resibo.adapters.storage import get_storage
from resibo.config import get_settings
from resibo.db import new_session
from resibo.models import Receipt, Status
from resibo.schemas import (
    FILE_EXTENSIONS,
    CategoryTotal,
    ReceiptCreate,
    ReceiptCreated,
    ReceiptDetail,
    ReceiptOut,
    ReceiptUpdate,
    Summary,
)

router = APIRouter(prefix="/api")


def get_session() -> Iterator[Session]:
    with new_session() as session:
        yield session


def get_user_id(request: Request) -> str:
    """Who is calling.

    API Gateway has already checked the sign-in token before this code runs, and passes on what
    the token says. (Azure: the App Service "Easy Auth" headers.)
    """
    if get_settings().is_local:
        return "local-user"
    context = request.scope.get("aws.event", {}).get("requestContext", {})
    user_id = context.get("authorizer", {}).get("jwt", {}).get("claims", {}).get("sub")
    if not user_id:
        raise HTTPException(401, "Sign in to continue.")
    return user_id


Db = Annotated[Session, Depends(get_session)]
UserId = Annotated[str, Depends(get_user_id)]
Month = Annotated[str, Query(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$", examples=["2026-12"])]


def month_range(month: str) -> tuple[date, date]:
    """The first day of the month, and the first day of the next one."""
    year, number = map(int, month.split("-"))
    return date(year, number, 1), date(year + number // 12, number % 12 + 1, 1)


def find_receipt(db: Session, user_id: str, receipt_id: uuid.UUID) -> Receipt:
    receipt = db.scalar(select(Receipt).where(Receipt.id == receipt_id, Receipt.user_id == user_id))
    if receipt is None:
        raise HTTPException(404, "This receipt doesn't exist.")
    return receipt


def to_detail(receipt: Receipt) -> ReceiptDetail:
    summary = ReceiptOut.model_validate(receipt).model_dump()
    return ReceiptDetail(
        **summary, file_url=get_storage().view_url(receipt.storage_key), events=receipt.events
    )


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/receipts", status_code=201)
def create_receipt(body: ReceiptCreate, db: Db, user_id: UserId) -> ReceiptCreated:
    """Reserve a receipt and return a signed link. The browser then uploads straight to storage."""
    receipt_id = uuid.uuid4()
    owner = re.sub(r"[^A-Za-z0-9-]", "_", user_id)
    receipt = Receipt(
        id=receipt_id,
        user_id=user_id,
        filename=body.filename,
        storage_key=f"receipts/{owner}/{receipt_id}.{FILE_EXTENSIONS[body.content_type]}",
    )
    receipt.record("api")
    db.add(receipt)
    db.commit()
    return ReceiptCreated(
        receipt=ReceiptOut.model_validate(receipt),
        upload=get_storage().upload_target(receipt.storage_key, body.content_type),
    )


@router.get("/receipts")
def list_receipts(month: Month, db: Db, user_id: UserId) -> list[ReceiptOut]:
    """Receipts bought in the month, plus any that have no date yet so they never disappear."""
    start, end = month_range(month)
    in_month = (Receipt.purchased_on >= start) & (Receipt.purchased_on < end)
    query = (
        select(Receipt)
        .where(Receipt.user_id == user_id, or_(in_month, Receipt.purchased_on.is_(None)))
        .order_by(Receipt.purchased_on.desc().nulls_first(), Receipt.created_at.desc())
    )
    return [ReceiptOut.model_validate(receipt) for receipt in db.scalars(query)]


@router.get("/receipts/{receipt_id}")
def get_receipt(receipt_id: uuid.UUID, db: Db, user_id: UserId) -> ReceiptDetail:
    return to_detail(find_receipt(db, user_id, receipt_id))


@router.patch("/receipts/{receipt_id}")
def update_receipt(
    receipt_id: uuid.UUID, body: ReceiptUpdate, db: Db, user_id: UserId
) -> ReceiptDetail:
    """Save the person's corrections. This also rescues a receipt that could not be read."""
    receipt = find_receipt(db, user_id, receipt_id)
    receipt.vendor = body.vendor
    receipt.total = body.total
    receipt.purchased_on = body.purchased_on
    receipt.category = body.category
    receipt.status = Status.READY
    receipt.failure_reason = None
    db.commit()
    return to_detail(receipt)


@router.delete("/receipts/{receipt_id}", status_code=204)
def delete_receipt(receipt_id: uuid.UUID, db: Db, user_id: UserId) -> None:
    receipt = find_receipt(db, user_id, receipt_id)
    # The file goes first. If that fails, the receipt is still listed and can be deleted again.
    get_storage().delete(receipt.storage_key)
    db.delete(receipt)
    db.commit()


@router.get("/summary")
def get_summary(month: Month, db: Db, user_id: UserId) -> Summary:
    start, end = month_range(month)
    amount = func.sum(Receipt.total)
    rows = db.execute(
        select(Receipt.category, amount, func.count())
        .where(
            Receipt.user_id == user_id,
            Receipt.status == Status.READY,
            Receipt.purchased_on >= start,
            Receipt.purchased_on < end,
            Receipt.total.is_not(None),
        )
        .group_by(Receipt.category)
        .order_by(amount.desc(), Receipt.category)
    ).all()
    return Summary(
        month=month,
        currency=get_settings().currency,
        total=sum((row[1] for row in rows), Decimal("0.00")),
        receipt_count=sum(row[2] for row in rows),
        by_category=[CategoryTotal(category=row[0], total=row[1]) for row in rows],
    )


app = FastAPI(title="Resibo API")
app.include_router(router)
