import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine
from fastapi import HTTPException

import api
from models import Category, User
from ui.helpers import (
    budget_usage_rows,
    build_expense_category_chart,
    build_monthly_cashflow_chart,
    build_monthly_comparison_chart,
)


class BudgetFeatureTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SQLModel.metadata.create_all(self.engine)
        self.session = Session(self.engine)

        self.user = User(
            username="budget_test",
            email="budget-test@example.com",
            password_hash="test-hash",
        )
        self.session.add(self.user)
        self.session.commit()
        self.session.refresh(self.user)

        self.expense_category = Category(
            user_id=self.user.id,
            name="Ăn uống",
            category_type="expense",
        )
        self.income_category = Category(
            user_id=self.user.id,
            name="Lương",
            category_type="income",
        )
        self.session.add(self.expense_category)
        self.session.add(self.income_category)
        self.session.commit()
        self.session.refresh(self.expense_category)
        self.session.refresh(self.income_category)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_create_and_list_monthly_budget(self):
        created = api.create_budget(
            api.BudgetCreate(
                category_id=self.expense_category.id,
                year=2026,
                month=1,
                amount=Decimal("1000000"),
            ),
            self.user,
            self.session,
        )
        listed = api.read_budgets(
            year=2026,
            month=1,
            current_user=self.user,
            session=self.session,
        )

        self.assertEqual(created["category_name"], "Ăn uống")
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["amount"], Decimal("1000000"))

        updated = api.update_budget(
            created["id"],
            api.BudgetUpdate(amount=Decimal("1500000")),
            self.user,
            self.session,
        )
        self.assertEqual(updated["amount"], Decimal("1500000"))

        api.delete_budget(created["id"], self.user, self.session)
        self.assertEqual(
            api.read_budgets(
                year=2026,
                month=1,
                current_user=self.user,
                session=self.session,
            ),
            [],
        )

    def test_budget_is_unique_per_category_and_month(self):
        payload = api.BudgetCreate(
            category_id=self.expense_category.id,
            year=2026,
            month=1,
            amount=Decimal("1000000"),
        )
        api.create_budget(payload, self.user, self.session)

        with self.assertRaises(HTTPException) as error:
            api.create_budget(payload, self.user, self.session)

        self.assertEqual(error.exception.status_code, 409)

    def test_budget_only_accepts_expense_categories(self):
        with self.assertRaises(HTTPException) as error:
            api.create_budget(
                api.BudgetCreate(
                    category_id=self.income_category.id,
                    year=2026,
                    month=1,
                    amount=Decimal("1000000"),
                ),
                self.user,
                self.session,
            )

        self.assertEqual(error.exception.status_code, 400)

    def test_budget_keeps_its_category_expense_only(self):
        created = api.create_budget(
            api.BudgetCreate(
                category_id=self.expense_category.id,
                year=2026,
                month=1,
                amount=Decimal("1000000"),
            ),
            self.user,
            self.session,
        )

        with self.assertRaises(HTTPException) as delete_error:
            api.delete_category(
                self.expense_category.id,
                self.user,
                self.session,
            )
        self.assertEqual(delete_error.exception.status_code, 400)

        with self.assertRaises(HTTPException) as update_error:
            api.update_category(
                self.expense_category.id,
                api.CategoryCreate(
                    name="Ăn uống",
                    category_type="income",
                ),
                self.user,
                self.session,
            )
        self.assertEqual(update_error.exception.status_code, 400)
        api.delete_budget(created["id"], self.user, self.session)

    def test_budget_usage_counts_only_matching_month_expenses(self):
        budget = {
            "id": 1,
            "category_id": self.expense_category.id,
            "category_name": self.expense_category.name,
            "amount": Decimal("100000"),
        }
        transactions = [
            SimpleNamespace(
                transaction_type="expense",
                category_id=self.expense_category.id,
                amount=Decimal("120000"),
                transaction_date=date(2026, 1, 15),
            ),
            SimpleNamespace(
                transaction_type="income",
                category_id=self.expense_category.id,
                amount=Decimal("50000"),
                transaction_date=date(2026, 1, 16),
            ),
            SimpleNamespace(
                transaction_type="expense",
                category_id=self.expense_category.id,
                amount=Decimal("90000"),
                transaction_date=date(2025, 12, 31),
            ),
        ]

        row = budget_usage_rows([budget], transactions, 2026, 1)[0]

        self.assertEqual(row["spent"], Decimal("120000"))
        self.assertEqual(row["remaining"], Decimal("-20000"))
        self.assertEqual(row["percentage"], 120.0)

    def test_expense_category_chart_is_a_donut(self):
        transaction = SimpleNamespace(
            transaction_type="expense",
            category_id=self.expense_category.id,
            amount=Decimal("25000"),
            transaction_date=date(2026, 1, 15),
        )
        chart = build_expense_category_chart(
            [transaction],
            [self.expense_category],
            2026,
            1,
        )

        self.assertEqual(chart.data[0].type, "pie")
        self.assertEqual(chart.data[0].hole, 0.66)
        self.assertEqual(chart.data[0].textinfo, "percent")
        self.assertEqual(chart.layout.transition.duration, 620)

    def test_monthly_charts_include_interactive_income_and_expense_series(self):
        transactions = [
            SimpleNamespace(
                transaction_type="expense",
                category_id=self.expense_category.id,
                amount=Decimal("25000"),
                description="Ăn trưa",
                transaction_date=date(2026, 1, 15),
            ),
            SimpleNamespace(
                transaction_type="income",
                category_id=self.income_category.id,
                amount=Decimal("5000000"),
                description="Lương",
                transaction_date=date(2026, 1, 25),
            ),
        ]

        line_chart = build_monthly_cashflow_chart(
            transactions,
            [self.expense_category, self.income_category],
            2026,
            1,
        )
        bar_chart = build_monthly_comparison_chart(
            transactions,
            [self.expense_category, self.income_category],
            2026,
            1,
        )

        self.assertEqual(
            [trace.name for trace in line_chart.data],
            ["Thu nhập", "Chi tiêu"],
        )
        self.assertEqual(line_chart.data[0].type, "scatter")
        self.assertIn("%{y:,.0f}", line_chart.data[0].hovertemplate)
        self.assertEqual(line_chart.layout.font.color, "#374151")
        self.assertEqual(line_chart.layout.yaxis.gridcolor, "#e5e7eb")
        self.assertEqual(line_chart.data[1].line.color, "#dc2626")
        self.assertEqual(line_chart.layout.transition.duration, 620)
        self.assertEqual(line_chart.layout.transition.easing, "cubic-in-out")
        self.assertEqual(line_chart.data[0].fill, "tozeroy")
        self.assertEqual(bar_chart.data[0].type, "bar")
        self.assertEqual(bar_chart.layout.barmode, "group")

    def test_monthly_trend_keeps_latest_data_when_selected_period_is_empty(self):
        transaction = SimpleNamespace(
            transaction_type="expense",
            category_id=self.expense_category.id,
            amount=Decimal("25000"),
            description="Ăn trưa",
            transaction_date=date(2026, 3, 15),
        )

        chart = build_monthly_cashflow_chart(
            [transaction],
            [self.expense_category],
            2026,
            11,
        )

        self.assertIsNotNone(chart)
        self.assertEqual(
            list(chart.data[1].x),
            [
                "10/2025",
                "11/2025",
                "12/2025",
                "01/2026",
                "02/2026",
                "03/2026",
            ],
        )
        self.assertEqual(list(chart.data[1].y), [0, 0, 0, 0, 0, 25000])


if __name__ == "__main__":
    unittest.main()
