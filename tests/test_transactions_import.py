import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import call, patch

from streamlit.testing.v1 import AppTest

import ui.views.transactions as transactions_view


class TransactionCsvImportTests(unittest.TestCase):
    def setUp(self):
        self.categories = [
            SimpleNamespace(
                id=1,
                name="Ăn uống",
                category_type="expense",
            ),
            SimpleNamespace(
                id=2,
                name="Lương",
                category_type="income",
            ),
        ]
        self.app_source = (
            "from ui.views.transactions import show_transactions\n"
            "show_transactions()"
        )

    def test_transaction_list_groups_filters_and_edit_actions(self):
        transactions = [
            SimpleNamespace(
                id=1,
                category_id=1,
                transaction_type="expense",
                amount=Decimal("12500"),
                description="Bữa trưa",
                transaction_date=date(2026, 11, 2),
            )
        ]
        with (
            patch.object(
                transactions_view,
                "load_data",
                return_value=(transactions, self.categories),
            ),
            patch.object(
                transactions_view.ui,
                "tabs",
                return_value="Danh sách giao dịch",
            ),
            patch.object(
                transactions_view.sac,
                "pagination",
                return_value=1,
            ),
        ):
            app = AppTest.from_string(
                self.app_source,
                default_timeout=20,
            )
            app.run()

        self.assertEqual(
            [entry.message for entry in app.exception],
            [],
        )
        # Bảng giao dịch hiển thị bằng shadcn table (bidi_component)
        self.assertTrue(app.get("bidi_component"))
        self.assertEqual(len(app.expander), 2)

    def test_imports_vietnamese_csv_rows_with_correct_types_and_amounts(self):
        csv_content = (
            "Ngày,Loại,Danh mục,Số tiền,Mô tả\n"
            "2026-11-02,Chi tiêu,Ăn uống,12500,Bữa trưa\n"
            "2026-11-03,income,Lương,5000000,Lương tháng"
        )
        with (
            patch.object(
                transactions_view,
                "load_data",
                return_value=([], self.categories),
            ),
            patch.object(
                transactions_view.ui,
                "tabs",
                return_value="Nhập CSV",
            ),
            patch.object(
                transactions_view,
                "create_transaction_api",
                return_value=(True, {}),
            ) as create_transaction,
            patch.object(transactions_view.st, "rerun"),
        ):
            app = AppTest.from_string(self.app_source, default_timeout=20)
            app.run()
            app.file_uploader[0].set_value(
                ("giao-dich.csv", csv_content.encode("utf-8"), "text/csv")
            )
            app.run()
            app.button[0].click()
            app.run()

        self.assertEqual(
            [entry.message for entry in app.exception],
            [],
        )
        self.assertEqual(
            create_transaction.call_args_list,
            [
                call(
                    category_id=1,
                    transaction_type="expense",
                    amount=Decimal("12500"),
                    description="Bữa trưa",
                    transaction_date=date(2026, 11, 2),
                ),
                call(
                    category_id=2,
                    transaction_type="income",
                    amount=Decimal("5000000"),
                    description="Lương tháng",
                    transaction_date=date(2026, 11, 3),
                ),
            ],
        )
        self.assertEqual(
            app.session_state["flash_notifications"],
            [{
                "kind": "success",
                "message": "Nhập CSV thành công: 2/2 dòng.",
            }],
        )

    def test_missing_csv_columns_are_reported_without_api_calls(self):
        with patch.object(
            transactions_view,
            "load_data",
            return_value=([], self.categories),
        ), patch.object(
            transactions_view.ui,
            "tabs",
            return_value="Nhập CSV",
        ), patch.object(
            transactions_view,
            "create_transaction_api",
        ) as create_transaction:
            app = AppTest.from_string(self.app_source, default_timeout=20)
            app.run()
            app.file_uploader[0].set_value(
                (
                    "giao-dich.csv",
                    "Ngày,Danh mục\n2026-11-02,Ăn uống".encode("utf-8"),
                    "text/csv",
                )
            )
            app.run()

        self.assertEqual(create_transaction.call_count, 0)
        self.assertTrue(
            any("File CSV thiếu cột:" in error.value for error in app.error)
        )
        self.assertEqual(
            [entry.message for entry in app.exception],
            [],
        )


if __name__ == "__main__":
    unittest.main()
