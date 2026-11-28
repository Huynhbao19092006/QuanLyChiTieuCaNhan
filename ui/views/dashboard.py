"""Trang tổng quan tài chính."""

import calendar
import html
from datetime import date, timedelta
from decimal import Decimal

import streamlit as st

from api_client import get_budgets_api
import pandas as pd
import streamlit_shadcn_ui as ui

from ui.helpers import (
    budget_usage_rows,
    category_name,
    get_api_error,
    get_user_value,
    load_data,
)
from ui.shadcn import empty, millions, money, palette, records_table, tone


MONTH_NAMES = [
    "Tháng 1",
    "Tháng 2",
    "Tháng 3",
    "Tháng 4",
    "Tháng 5",
    "Tháng 6",
    "Tháng 7",
    "Tháng 8",
    "Tháng 9",
    "Tháng 10",
    "Tháng 11",
    "Tháng 12",
]

WEEKDAY_NAMES = [
    "Thứ Hai",
    "Thứ Ba",
    "Thứ Tư",
    "Thứ Năm",
    "Thứ Sáu",
    "Thứ Bảy",
    "Chủ Nhật",
]


def _period_total(transactions, transaction_type, end_date):
    return sum(
        (
            item.amount
            for item in transactions
            if item.transaction_type == transaction_type
            and item.transaction_date <= end_date
        ),
        start=Decimal("0"),
    )


def _comparison_message(current, previous, has_previous):
    if not has_previous:
        return "Chưa có dữ liệu kỳ trước", "neutral"

    difference = current - previous
    if difference == 0:
        return "Không đổi so với tháng trước", "neutral"

    direction = "↑" if difference > 0 else "↓"
    sign = "+" if difference > 0 else "−"
    return (
        f"{direction} {sign}{money(abs(difference))} "
        "so với tháng trước",
        "positive" if difference > 0 else "negative",
    )


def _previous_month(year, month):
    first_day = date(year, month, 1)
    previous_day = first_day - timedelta(days=1)
    return previous_day.year, previous_day.month


def _navigate_to_transactions():
    st.session_state["active_page"] = "Giao dịch"
    st.session_state["sidebar_menu"] = "Giao dịch"


def _show_recent_transactions(transactions, categories):
    if not transactions:
        empty("Chưa có giao dịch", "Thêm giao dịch đầu tiên để theo dõi dòng tiền.", key="dash_recent_empty")
        return

    recent = sorted(
        transactions,
        key=lambda item: (item.transaction_date, getattr(item, "id", 0)),
        reverse=True,
    )[:6]
    rows = []
    for t in recent:
        category = category_name(t.category_id, categories)
        sign = "+" if t.transaction_type == "income" else "−"
        rows.append({
            "date": t.transaction_date.strftime("%d/%m"),
            "desc": (t.description or "").strip() or "—",
            "cat": category,
            "amount": f"{sign}{money(t.amount)}",
        })
    records_table(
        rows,
        [("date", "Ngày", "left"), ("desc", "Mô tả", "left"),
         ("cat", "Danh mục", "left"), ("amount", "Số tiền", "right")],
        key="dash_recent_table",
    )


def show_dashboard():
    transactions, categories = load_data()
    today = date.today()
    username = html.escape(str(get_user_value("username") or "bạn"))
    today_label = (
        f"{WEEKDAY_NAMES[today.weekday()]}, "
        f"{today.day:02d}/{today.month:02d}/{today.year}"
    )

    st.markdown(
        f"""
        <div class="dashboard-banner">
            <div class="dashboard-banner-copy">
                <h2>Xin chào, {username}</h2>
                <p>{today_label}. Đây là tình hình thu chi tháng bạn chọn.</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    year_options = {today.year}
    year_options.update(
        transaction.transaction_date.year
        for transaction in transactions
    )
    saved_year = st.session_state.get("dashboard_year")
    if saved_year is not None:
        year_options.add(saved_year)
    years = sorted(year_options)

    filter_cols = st.columns([1.2, 1, 1.2])
    with filter_cols[0]:
        month = st.selectbox(
            "Kỳ thống kê",
            options=range(1, 13),
            index=today.month - 1,
            format_func=lambda value: MONTH_NAMES[value - 1],
            key="dashboard_month",
        )
    with filter_cols[1]:
        year = st.selectbox(
            "Năm",
            options=years,
            index=years.index(saved_year)
            if saved_year in years
            else years.index(today.year),
            key="dashboard_year",
        )
    with filter_cols[2]:
        st.button(
            "＋  Thêm giao dịch",
            type="primary",
            width="stretch",
            key="dashboard_quick_add",
            on_click=_navigate_to_transactions,
        )

    period_end = date(
        year,
        month,
        calendar.monthrange(year, month)[1],
    )
    previous_year, previous_month = _previous_month(year, month)
    previous_period_end = date(
        previous_year,
        previous_month,
        calendar.monthrange(previous_year, previous_month)[1],
    )
    period_transactions = [
        item
        for item in transactions
        if (
            item.transaction_date.year == year
            and item.transaction_date.month == month
        )
    ]
    previous_transactions = [
        item
        for item in transactions
        if (
            item.transaction_date.year == previous_year
            and item.transaction_date.month == previous_month
        )
    ]
    has_previous_period = bool(previous_transactions)

    period_income = sum(
        (
            item.amount
            for item in period_transactions
            if item.transaction_type == "income"
        ),
        start=Decimal("0"),
    )
    period_expense = sum(
        (
            item.amount
            for item in period_transactions
            if item.transaction_type == "expense"
        ),
        start=Decimal("0"),
    )
    previous_income = sum(
        (
            item.amount
            for item in previous_transactions
            if item.transaction_type == "income"
        ),
        start=Decimal("0"),
    )
    previous_expense = sum(
        (
            item.amount
            for item in previous_transactions
            if item.transaction_type == "expense"
        ),
        start=Decimal("0"),
    )
    current_balance = (
        _period_total(transactions, "income", period_end)
        - _period_total(transactions, "expense", period_end)
    )
    previous_balance = (
        _period_total(transactions, "income", previous_period_end)
        - _period_total(transactions, "expense", previous_period_end)
    )

    budget_result = []
    budget_loaded = False
    budget_error = None
    if st.session_state.get("access_token"):
        budget_success, budget_result = get_budgets_api(year, month)
        if budget_success:
            budget_loaded = True
        else:
            budget_error = get_api_error(budget_result)
            budget_result = []

    budget_rows = budget_usage_rows(
        budget_result,
        transactions,
        year,
        month,
    )
    total_budget = sum(
        (row["amount"] for row in budget_rows),
        start=Decimal("0"),
    )
    total_budget_spent = sum(
        (row["spent"] for row in budget_rows),
        start=Decimal("0"),
    )
    budget_remaining = total_budget - total_budget_spent

    if budget_error:
        budget_value = "Không tải được"
        budget_comparison = "Không thể so sánh kỳ này"
        budget_tone = "neutral"
    elif budget_loaded and budget_rows:
        budget_value = money(budget_remaining)
        budget_comparison, budget_tone = _comparison_message(
            budget_remaining,
            Decimal("0"),
            False,
        )
        previous_budget_success, previous_budgets = get_budgets_api(
            previous_year,
            previous_month,
        )
        if previous_budget_success and previous_budgets:
            previous_budget_rows = budget_usage_rows(
                previous_budgets,
                transactions,
                previous_year,
                previous_month,
            )
            previous_remaining = sum(
                (
                    row["remaining"]
                    for row in previous_budget_rows
                ),
                start=Decimal("0"),
            )
            budget_comparison, budget_tone = _comparison_message(
                budget_remaining,
                previous_remaining,
                True,
            )
        elif not previous_budget_success:
            st.warning(
                "Không thể tải ngân sách kỳ trước để so sánh."
            )
    else:
        budget_value = "Chưa thiết lập"
        budget_comparison = "Chưa có ngân sách trong kỳ này"
        budget_tone = "neutral"

    balance_comparison, balance_tone = _comparison_message(
        current_balance,
        previous_balance,
        has_previous_period,
    )
    income_comparison, income_tone = _comparison_message(
        period_income,
        previous_income,
        has_previous_period,
    )
    expense_comparison, expense_tone = _comparison_message(
        period_expense,
        previous_expense,
        has_previous_period,
    )
    if expense_tone == "positive":
        expense_tone = "negative"
    elif expense_tone == "negative":
        expense_tone = "positive"

    delta_balance, _ = _comparison_message(current_balance, previous_balance, has_previous_period)
    delta_income, _ = _comparison_message(period_income, previous_income, has_previous_period)
    delta_expense, _ = _comparison_message(period_expense, previous_expense, has_previous_period)

    metric_cols = st.columns(5)
    with metric_cols[0], st.container(key="hl-balance"):
        ui.metric_card("Tổng số dư", money(current_balance), description=delta_balance, key="dash_m_balance")
    with metric_cols[1]:
        ui.metric_card("Thu nhập tháng", money(period_income), description=delta_income, key="dash_m_income")
    with metric_cols[2]:
        ui.metric_card("Chi tiêu tháng", money(period_expense), description=delta_expense, key="dash_m_expense")
    with metric_cols[3]:
        ui.metric_card(
            "Số giao dịch",
            f"{len(period_transactions):,}".replace(",", "."),
            description=f"{month}/{year}",
            key="dash_m_transactions",
        )
    with metric_cols[4]:
        budget_desc = (
            f"Đã dùng {float(total_budget_spent / total_budget * 100):.0f}% hạn mức"
            if budget_rows and total_budget
            else budget_comparison
        )
        ui.metric_card("Ngân sách còn lại", budget_value, description=budget_desc, key="dash_m_budget")

    if budget_error:
        st.error(f"Không thể tải ngân sách: {budget_error}")

    # ---------- Biểu đồ ----------
    expense_totals = {}
    for item in period_transactions:
        if item.transaction_type == "expense":
            name = category_name(item.category_id, categories)
            expense_totals[name] = expense_totals.get(name, Decimal("0")) + item.amount

    monthly = _six_month_frame(transactions, year, month)

    chart_cols = st.columns([1.55, 1], gap="medium")
    with chart_cols[0]:
        with palette("cashflow", "dash"):
            if monthly["Thu nhập"].sum() or monthly["Chi tiêu"].sum():
                ui.bar_chart(
                    monthly,
                    x="Tháng",
                    y={"Thu nhập": "Thu nhập", "Chi tiêu": "Chi tiêu"},
                    title="Thu chi 6 tháng gần nhất",
                    description="Đơn vị: triệu đồng",
                    key="dash_bar",
                )
            else:
                empty("Chưa có dữ liệu", "Thêm giao dịch để xem biến động thu chi.", key="dash_bar_empty")
    with chart_cols[1]:
        with palette("category", "dash"):
            if expense_totals:
                pie_df = pd.DataFrame(
                    sorted(
                        ({"Danh mục": k, "Triệu đồng": millions(v)} for k, v in expense_totals.items()),
                        key=lambda r: -r["Triệu đồng"],
                    )[:5]
                )
                ui.pie_chart(
                    pie_df,
                    names="Danh mục",
                    values="Triệu đồng",
                    donut=True,
                    title="Cơ cấu chi tiêu",
                    description=f"Tổng chi {money(period_expense)} trong {MONTH_NAMES[month - 1].lower()}/{year}",
                    key="dash_pie",
                )
            else:
                empty("Chưa có khoản chi", "Kỳ đã chọn chưa có giao dịch chi tiêu.", key="dash_pie_empty")
        if expense_totals:
            with st.container(border=True, key="card-dash-top"):
                st.markdown('<div class="section-head"><h3>Chi nhiều nhất tháng này</h3></div>',
                            unsafe_allow_html=True)
                top = sorted(expense_totals.items(), key=lambda kv: -kv[1])[:3]
                records_table(
                    [
                        {
                            "cat": name,
                            "amount": money(value),
                            "share": f"{float(value / period_expense * 100):.0f}%",
                        }
                        for name, value in top
                    ],
                    [("cat", "Danh mục", "left"), ("amount", "Số tiền", "right"), ("share", "Tỷ trọng", "right")],
                    key="dash_top_table",
                )

    # ---------- Ngân sách + Giao dịch gần đây ----------
    bottom_cols = st.columns([1, 1.35], gap="medium")
    with bottom_cols[0]:
        with st.container(border=True, key="card-dash-budget"):
            st.markdown('<div class="section-head"><h3>Ngân sách theo danh mục</h3>'
                        f'<p>{MONTH_NAMES[month - 1]}/{year}</p></div>', unsafe_allow_html=True)
            if budget_error:
                st.info("Không có dữ liệu ngân sách để hiển thị.")
            elif budget_rows:
                for row in sorted(budget_rows, key=lambda r: -r["percentage"]):
                    pct = row["percentage"]
                    level = "danger" if pct >= 100 else "warning" if pct >= 80 else "primary"
                    with tone(level, f"dash_{row['id']}"):
                        ui.progress(
                            min(pct, 100),
                            label=f"{row['category_name']}: {money(row['spent'])} / {money(row['amount'])}",
                            show_value=True,
                            key=f"dash_prog_{row['id']}",
                        )
            elif budget_loaded:
                empty("Chưa thiết lập ngân sách", "Tạo hạn mức theo danh mục trong mục Ngân sách.", key="dash_budget_empty")
    with bottom_cols[1]:
        with st.container(border=True, key="card-dash-recent"):
            head_cols = st.columns([3, 1.4])
            with head_cols[0]:
                st.markdown('<div class="section-head"><h3>Giao dịch gần đây</h3>'
                            '<p>6 giao dịch mới nhất</p></div>', unsafe_allow_html=True)
            with head_cols[1]:
                ui.button("Xem tất cả →", variant="outline", key="dash_view_all",
                          on_click=_navigate_to_transactions, width="stretch")
            _show_recent_transactions(transactions, categories)


def _six_month_frame(transactions, year, month):
    periods = []
    y, m = year, month
    for _ in range(6):
        periods.append((y, m))
        y, m = _previous_month(y, m)
    periods.reverse()
    rows = []
    for y, m in periods:
        inc = sum((t.amount for t in transactions if t.transaction_type == "income"
                   and t.transaction_date.year == y and t.transaction_date.month == m), Decimal("0"))
        exp = sum((t.amount for t in transactions if t.transaction_type == "expense"
                   and t.transaction_date.year == y and t.transaction_date.month == m), Decimal("0"))
        rows.append({"Tháng": f"T{m}/{str(y)[2:]}", "Thu nhập": millions(inc), "Chi tiêu": millions(exp)})
    return pd.DataFrame(rows)
