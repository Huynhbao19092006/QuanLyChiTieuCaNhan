import unittest

import pandas as pd

from ui.views.statistics import _group_cashflow_by_period


class StatisticsGroupingTests(unittest.TestCase):
    def setUp(self):
        self.transactions = pd.DataFrame([
            {"Ngày": pd.Timestamp("2026-03-02"), "Loại": "Thu nhập", "Số tiền": 1000000, "Danh mục": "Lương"},
            {"Ngày": pd.Timestamp("2026-03-04"), "Loại": "Chi tiêu", "Số tiền": 150000, "Danh mục": "Ăn uống"},
            {"Ngày": pd.Timestamp("2026-03-10"), "Loại": "Chi tiêu", "Số tiền": 250000, "Danh mục": "Di chuyển"},
        ])

    def test_group_by_day_keeps_each_date(self):
        totals, order = _group_cashflow_by_period(self.transactions, "Ngày")
        self.assertEqual(order, ["02/03/2026", "04/03/2026", "10/03/2026"])
        self.assertEqual(totals.loc["04/03/2026", "Chi tiêu"], 150000)

    def test_group_by_week_merges_same_week(self):
        totals, order = _group_cashflow_by_period(self.transactions, "Tuần")
        self.assertEqual(len(order), 2)
        self.assertEqual(totals["Chi tiêu"].sum(), 400000)

    def test_group_by_month_sums_income_and_expense(self):
        totals, order = _group_cashflow_by_period(self.transactions, "Tháng")
        self.assertEqual(order, ["03/2026"])
        self.assertEqual(totals.loc["03/2026", "Thu nhập"], 1000000)
        self.assertEqual(totals.loc["03/2026", "Chi tiêu"], 400000)


if __name__ == "__main__":
    unittest.main()
