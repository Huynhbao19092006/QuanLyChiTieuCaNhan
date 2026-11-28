
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlmodel import SQLModel, Field
from sqlalchemy import (
    CheckConstraint,
    Column,
    LargeBinary,
    Numeric,
    UniqueConstraint,
)


# ==================================================
# 1. USER - QUẢN LÝ NGƯỜI DÙNG
# ==================================================

class User(SQLModel, table=True):

    __tablename__ = "user"

    id: Optional[int] = Field(
        default=None,
        primary_key=True
    )

    username: str = Field(
        index=True,
        unique=True,
        min_length=3,
        max_length=50
    )

    email: str = Field(
        index=True,
        unique=True,
        max_length=254
    )

    password_hash: str = Field(
        max_length=255
    )

    avatar_data: Optional[bytes] = Field(
        default=None,
        sa_column=Column(LargeBinary, nullable=True),
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class PasswordResetToken(SQLModel, table=True):
    __tablename__ = "password_reset_token"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    token_hash: str = Field(unique=True, max_length=64)
    expires_at: datetime = Field(index=True)
    used_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


# ==================================================
# 2. CATEGORY - QUẢN LÝ DANH MỤC
# ==================================================

class Category(SQLModel, table=True):

    __tablename__ = "category"

    __table_args__ = (
        CheckConstraint(
            "category_type IN ('income', 'expense')",
            name="ck_category_type"
        ),

        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_category_name_not_empty"
        ),
    )

    id: Optional[int] = Field(
        default=None,
        primary_key=True
    )

    user_id: int = Field(
        foreign_key="user.id",
        index=True
    )

    name: str = Field(
        min_length=1,
        max_length=100
    )

    category_type: str = Field(
        max_length=10
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


# ==================================================
# 3. TRANSACTION - QUẢN LÝ GIAO DỊCH
# ==================================================

class Transaction(SQLModel, table=True):

    __tablename__ = "transaction"

    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('income', 'expense')",
            name="ck_transaction_type"
        ),

        CheckConstraint(
            "amount > 0",
            name="ck_transaction_amount_positive"
        ),

        CheckConstraint(
            "length(description) <= 500",
            name="ck_transaction_description_length"
        ),
    )

    id: Optional[int] = Field(
        default=None,
        primary_key=True
    )

    user_id: int = Field(
        foreign_key="user.id",
        index=True
    )

    category_id: int = Field(
        foreign_key="category.id",
        index=True
    )

    transaction_type: str = Field(
        max_length=10
    )

    amount: Decimal = Field(
        sa_column=Column(
            Numeric(18, 2),
            nullable=False
        )
    )

    description: str = Field(
        default="",
        max_length=500
    )

    transaction_date: date = Field(
        default_factory=date.today,
        index=True
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


# ==================================================
# 4. BUDGET - NGÂN SÁCH THEO DANH MỤC VÀ THÁNG
# ==================================================

class Budget(SQLModel, table=True):

    __tablename__ = "budget"

    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="ck_budget_amount_positive",
        ),
        CheckConstraint(
            "month BETWEEN 1 AND 12",
            name="ck_budget_month_range",
        ),
        CheckConstraint(
            "year BETWEEN 2000 AND 9999",
            name="ck_budget_year_range",
        ),
        UniqueConstraint(
            "user_id",
            "category_id",
            "year",
            "month",
            name="uq_budget_user_category_period",
        ),
    )

    id: Optional[int] = Field(
        default=None,
        primary_key=True,
    )

    user_id: int = Field(
        foreign_key="user.id",
        index=True,
    )

    category_id: int = Field(
        foreign_key="category.id",
        index=True,
    )

    year: int
    month: int

    amount: Decimal = Field(
        sa_column=Column(
            Numeric(18, 2),
            nullable=False,
        )
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
