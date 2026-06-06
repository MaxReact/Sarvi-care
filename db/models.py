"""SQLAlchemy ORM models for Sarvi Care.

All monetary amounts are stored in UZS (so'm) as integers.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from config import settings

from .database import Base


class Customer(Base):
    __tablename__ = "customers"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    region: Mapped[Optional[str]] = mapped_column(String(255))
    address: Mapped[Optional[str]] = mapped_column(Text)
    telegram_username: Mapped[Optional[str]] = mapped_column(String(255))
    instagram: Mapped[Optional[str]] = mapped_column(String(255))
    language: Mapped[str] = mapped_column(String(2), default="uz")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    orders: Mapped[List["Order"]] = relationship(back_populates="customer")


class Passport(Base):
    __tablename__ = "passports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    holder_name: Mapped[str] = mapped_column(String(255))
    passport_number: Mapped[str] = mapped_column(String(50), index=True)
    limit_uzs: Mapped[int] = mapped_column(
        BigInteger, default=settings.default_passport_limit_uzs
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    orders: Mapped[List["Order"]] = relationship(back_populates="passport")


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("customers.telegram_id")
    )
    passport_id: Mapped[int] = mapped_column(Integer, ForeignKey("passports.id"))
    platform: Mapped[str] = mapped_column(String(20))  # yandex/ozon/wb
    order_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    status: Mapped[str] = mapped_column(
        String(20), default="ordered"
    )  # ordered/sold/cancelled
    total_cost_uzs: Mapped[int] = mapped_column(BigInteger)  # tan narx (majburiy)
    total_sale_uzs: Mapped[Optional[int]] = mapped_column(BigInteger)  # sotuv narxi
    notes: Mapped[Optional[str]] = mapped_column(Text)

    customer: Mapped["Customer"] = relationship(back_populates="orders")
    passport: Mapped["Passport"] = relationship(back_populates="orders")
    items: Mapped[List["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id"))
    product_name: Mapped[str] = mapped_column(String(255))
    qty: Mapped[int] = mapped_column(Integer, default=1)
    unit_cost_uzs: Mapped[int] = mapped_column(BigInteger)
    unit_sale_uzs: Mapped[Optional[int]] = mapped_column(BigInteger)

    order: Mapped["Order"] = relationship(back_populates="items")


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    media_type: Mapped[str] = mapped_column(
        String(20)
    )  # photo/voice/video/video_note/text
    file_id: Mapped[Optional[str]] = mapped_column(String(255))  # Telegram file_id
    text: Mapped[Optional[str]] = mapped_column(Text)
    has_buy_button: Mapped[bool] = mapped_column(Boolean, default=False)
    buy_button_text: Mapped[Optional[str]] = mapped_column(String(255))
    language: Mapped[str] = mapped_column(String(4), default="both")  # uz/ru/both
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class Broadcast(Base):
    __tablename__ = "broadcasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(Integer, ForeignKey("posts.id"))
    segment: Mapped[str] = mapped_column(String(50))
    language: Mapped[str] = mapped_column(String(4), default="both")
    sent_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
