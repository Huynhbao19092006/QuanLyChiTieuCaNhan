import unittest

import pandas as pd

from ui.views.statistics import (
    _build_category_chart,
    _build_cashflow_chart,
    _build_cashflow_trend_chart,
)


class StatisticsChartTests(unittest.TestCase):
    def setUp(self):
        self.transactions = pd.DataFrame([
            {
                "Ngày": pd.Timestamp("2026-03-02"),
                "Loại": "Thu nhập",
                "Số tiền": 1000000,
                "Danh mục": "Lương",
            },
            {
                "Ngày": pd.Timestamp("2026-03-04"),
                "Loại": "Chi tiêu",
                "Số tiền": 150000,
                "Danh mục": "Ăn uống",
            },
            {
                "Ngày": pd.Timestamp("2026-03-10"),
                "Loại": "Chi tiêu",
                "Số tiền": 250000,
                "Danh mục": "Di chuyển",
            },
        ])

    def test_cashflow_chart_supports_day_week_and_month(self):
        daily = _build_cashflow_chart(self.transactions, "Ngày")
        weekly = _build_cashflow_chart(self.transactions, "Tuần")
        monthly = _build_cashflow_chart(self.transactions, "Tháng")
        trend = _build_cashflow_trend_chart(self.transactions, "Ngày")

        self.assertEqual(daily.data[0].type, "bar")
        self.assertEqual(len(daily.data[0].x), 3)
        weekly_periods = {
            value
            for trace in weekly.data
            for value in trace.x
        }
        self.assertEqual(len(weekly_periods), 2)
        self.assertEqual(list(monthly.data[0].x), ["03/2026"])
        self.assertEqual(monthly.layout.barmode, "group")
        self.assertEqual(trend.data[0].type, "scatter")
        self.assertEqual(trend.data[0].mode, "lines+markers")

    def test_category_chart_shows_real_shares_and_hover_values(self):
        expenses = self.transactions[
            self.transactions["Loại"] == "Chi tiêu"
        ]
        chart = _build_category_chart(expenses)

        self.assertEqual(chart.data[0].type, "pie")
        self.assertEqual(chart.data[0].hole, 0.62)
        self.assertEqual(chart.data[0].textinfo, "percent")
        self.assertIn("%{value:,.0f}", chart.data[0].hovertemplate)


if __name__ == "__main__":
    unittest.main()
