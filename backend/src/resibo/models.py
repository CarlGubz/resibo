"""Database tables."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Date, DateTime, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Status(StrEnum):
    READING = "reading"  # waiting for the photo, or for the text to be read
    READY = "ready"
    FAILED = "failed"


class Category(StrEnum):
    GROCERIES = "groceries"
    DINING = "dining"
    TRANSPORT = "transport"
    UTILITIES = "utilities"
    HEALTH = "health"
    SHOPPING = "shopping"
    OTHER = "other"


def utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Receipt(Base):
    __tablename__ = "receipts"
    __table_args__ = (Index("ix_receipts_user_purchased", "user_id", "purchased_on"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[str] = mapped_column(String(128))
    filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(16), default=Status.READING)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    vendor: Mapped[str | None] = mapped_column(String(200))
    total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    purchased_on: Mapped[date | None] = mapped_column(Date)
    category: Mapped[str] = mapped_column(String(16), default=Category.OTHER)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    events: Mapped[list["ReceiptEvent"]] = relationship(
        order_by="ReceiptEvent.at", cascade="all, delete-orphan", passive_deletes=True
    )

    def record(self, function: str, at: datetime | None = None) -> None:
        """Note which Lambda function touched this receipt. The app shows this as a timeline."""
        self.events.append(ReceiptEvent(function=function, at=at or utc_now()))


class ReceiptEvent(Base):
    __tablename__ = "receipt_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("receipts.id", ondelete="CASCADE"), index=True
    )
    function: Mapped[str] = mapped_column(String(32))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
