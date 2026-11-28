import unittest
from datetime import date
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

import ui.views.export as export_view


class ExportFileTests(unittest.TestCase):
    def setUp(self):
        self.dataframe = pd.DataFrame([
            {
                "Ngày": date(2026, 11, 1),
                "Loại": "Thu nhập",
                "Danh mục": "Lương",
                "Số tiền": 5000000,
                "Mô tả": "Lương tháng 11",
            },
            {
                "Ngày": date(2026, 11, 2),
                "Loại": "Chi tiêu",
                "Danh mục": "Ăn uống",
                "Số tiền": 25000,
                "Mô tả": "Bữa trưa",
            },
        ])

    def test_csv_export_preserves_vietnamese_data(self):
        csv_data = export_view._build_csv_export(self.dataframe)

        self.assertTrue(csv_data.startswith(b"\xef\xbb\xbf"))
        exported = pd.read_csv(
            BytesIO(csv_data),
            encoding="utf-8-sig",
        )
        self.assertEqual(exported["Danh mục"].tolist(), ["Lương", "Ăn uống"])
        self.assertEqual(exported["Số tiền"].tolist(), [5000000, 25000])

    def test_excel_export_contains_transactions_and_summary(self):
        excel_data = export_view._build_excel_export(self.dataframe)

        with pd.ExcelFile(BytesIO(excel_data)) as workbook:
            self.assertEqual(
                workbook.sheet_names,
                ["Giao dịch", "Tổng quan"],
            )
            transactions = pd.read_excel(workbook, sheet_name="Giao dịch")
            summary = pd.read_excel(workbook, sheet_name="Tổng quan")

        self.assertEqual(len(transactions), 2)
        self.assertEqual(summary["Số tiền"].tolist(), [5000000, 25000])


class ExportViewTests(unittest.TestCase):
    def setUp(self):
        self.categories = [
            SimpleNamespace(
                id=1,
                name="Lương",
                category_type="income",
            ),
            SimpleNamespace(
                id=2,
                name="Ăn uống",
                category_type="expense",
            ),
        ]
        self.transactions = [
            SimpleNamespace(
                id=1,
                category_id=1,
                transaction_type="income",
                amount=Decimal("5000000"),
                description="Lương tháng 11",
                transaction_date=date(2026, 11, 1),
            ),
            SimpleNamespace(
                id=2,
                category_id=2,
                transaction_type="expense",
                amount=Decimal("25000"),
                description="Bữa trưa",
                transaction_date=date(2026, 11, 2),
            ),
        ]

    def _render(self, data):
        with patch.object(export_view, "load_data", return_value=data):
            app = AppTest.from_string(
                "from ui.views.export import show_export\nshow_export()",
                default_timeout=20,
            ).run()

        errors = [entry.message for entry in app.exception]
        self.assertEqual(errors, [])
        return app

    def test_empty_export_shows_no_downloads(self):
        app = self._render(([], []))

        self.assertEqual(len(app.download_button), 0)
        self.assertTrue(app.get("bidi_component"))

    def test_populated_export_shows_csv_excel_and_pdf_downloads(self):
        app = self._render((self.transactions, self.categories))

        self.assertEqual(
            [button.label for button in app.download_button],
            ["Tải xuống CSV", "Tải xuống Excel", "Tải xuống PDF"],
        )
        # Bảng xem trước hiển thị bằng shadcn table (bidi_component)
        self.assertTrue(app.get("bidi_component"))


if __name__ == "__main__":
    unittest.main()
