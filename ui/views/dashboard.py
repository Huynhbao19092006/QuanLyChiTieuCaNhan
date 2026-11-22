"""Trang tổng quan tài chính."""

import calendar
import html
from datetime import date, timedelta
from decimal import Decimal

import streamlit as st

from api_client import get_budgets_api
from ui.components import show_empty_state
from ui.helpers import (
    build_expense_category_chart,
    build_monthly_cashflow_chart,
    build_monthly_comparison_chart,
    budget_usage_rows,
    category_name,
    category_visual,
    format_money,
    get_api_error,
    get_user_value,
    load_data,
)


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
        f"{direction} {sign}{format_money(abs(difference))} "
        "so với tháng trước",
        "positive" if difference > 0 else "negative",
    )


def _metric_card(title, value, icon, variant, comparison, tone):
    st.markdown(
        f"""
        <div class="metric-card metric-card--{variant}">
            <div class="metric-card-heading">
                <span class="metric-icon">{html.escape(icon)}</span>
                <span class="metric-label">{html.escape(title)}</span>
            </div>
            <div class="metric-value">{html.escape(str(value))}</div>
            <div class="metric-change metric-change--{tone}">
                {html.escape(comparison)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _previous_month(year, month):
    first_day = date(year, month, 1)
    previous_day = first_day - timedelta(days=1)
    return previous_day.year, previous_day.month


def _navigate_to_transactions():
    st.session_state["desktop_navigation"] = "Giao dịch"


def _show_recent_transactions(transactions, categories):
    st.subheader("Giao dịch gần đây")
    if not transactions:
        show_empty_state(
            "Chưa có giao dịch gần đây",
            "Thêm giao dịch đầu tiên để theo dõi dòng tiền.",
            icon="SwapOutlined",
        )
        return

    recent = sorted(
        transactions,
        key=lambda item: (
            item.transaction_date,
            getattr(item, "id", 0),
        ),
        reverse=True,
    )[:6]

    for transaction in recent:
        category = category_name(transaction.category_id, categories)
        icon, color = category_visual(
            category,
            transaction.transaction_type,
        )
        description = (
            transaction.description.strip()
            if transaction.description
            else "Không có ghi chú"
        )
        is_income = transaction.transaction_type == "income"
        amount_sign = "+" if is_income else "−"
        amount_class = "income" if is_income else "expense"
        transaction_type = "Thu nhập" if is_income else "Chi tiêu"

        st.markdown(
            f"""
            <div class="recent-transaction">
                <span class="recent-transaction-icon"
                    style="--category-color:{color}">
                    {html.escape(icon)}
                </span>
                <span class="recent-transaction-info">
                    <strong>{html.escape(category)}</strong>
                    <small>{html.escape(description)}</small>
                </span>
                <span class="recent-transaction-date">
                    {transaction.transaction_date.strftime("%d/%m/%Y")}
                </span>
                <span class="recent-transaction-amount
                    recent-transaction-amount--{amount_class}">
                    <small>{transaction_type}</small>
                    <strong>{amount_sign}{format_money(transaction.amount)}</strong>
                </span>
            </div>
            """,
            unsafe_allow_html=True,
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
                <span class="dashboard-eyebrow">TỔNG QUAN TÀI CHÍNH</span>
                <h2>Xin chào, {username} 👋</h2>
                <p>{today_label} · Mọi khoản thu chi, rõ ràng trong tầm tay.</p>
            </div>
            <span class="dashboard-banner-mark">₫</span>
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
        budget_value = format_money(budget_remaining)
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

    metric_cols = st.columns(4)
    with metric_cols[0]:
        _metric_card(
            "Tổng số dư",
            format_money(current_balance),
            "₫",
            "balance" if current_balance >= 0 else "balance-negative",
            balance_comparison,
            balance_tone,
        )
    with metric_cols[1]:
        _metric_card(
            "Tổng thu nhập",
            format_money(period_income),
            "↗",
            "income",
            income_comparison,
            income_tone,
        )
    with metric_cols[2]:
        _metric_card(
            "Tổng chi tiêu",
            format_money(period_expense),
            "↘",
            "expense",
            expense_comparison,
            expense_tone,
        )
    with metric_cols[3]:
        _metric_card(
            "Còn lại ngân sách",
            budget_value,
            "◷",
            (
                "budget-negative"
                if budget_remaining < 0 and budget_rows
                else "budget"
            ),
            budget_comparison,
            budget_tone,
        )

    if budget_error:
        st.error(f"Không thể tải ngân sách: {budget_error}")

    chart_cols = st.columns([1, 1.5])
    with chart_cols[0]:
        with st.container(border=True):
            st.subheader("Cơ cấu chi tiêu")
            expense_chart = build_expense_category_chart(
                period_transactions,
                categories,
                year,
                month,
            )
            if expense_chart is None:
                show_empty_state(
                    "Chưa có khoản chi",
                    "Kỳ đã chọn chưa có giao dịch chi tiêu.",
                    icon="PieChartOutlined",
                )
            else:
                st.plotly_chart(
                    expense_chart,
                    use_container_width=True,
                    config={"displayModeBar": False},
                )

    with chart_cols[1]:
        with st.container(border=True):
            st.subheader("Xu hướng thu chi")
            trend_chart = build_monthly_cashflow_chart(
                transactions,
                categories,
                year,
                month,
            )
            if trend_chart is None:
                show_empty_state(
                    "Chưa có dữ liệu xu hướng",
                    "Thêm giao dịch để xem biến động thu chi.",
                    icon="LineChartOutlined",
                )
            else:
                st.plotly_chart(
                    trend_chart,
                    use_container_width=True,
                    config={"displayModeBar": False},
                )

    with st.container(border=True):
        st.subheader("So sánh theo tháng")
        monthly_chart = build_monthly_comparison_chart(
            transactions,
            categories,
            year,
            month,
        )
        if monthly_chart is None:
            show_empty_state(
                "Chưa có dữ liệu so sánh",
                "Chưa có giao dịch trong khoảng thời gian này.",
                icon="BarChartOutlined",
            )
        else:
            st.plotly_chart(
                monthly_chart,
                use_container_width=True,
                config={"displayModeBar": False},
            )

    st.subheader("Ngân sách theo danh mục")
    if budget_error:
        st.info("Không có dữ liệu ngân sách để hiển thị.")
    elif budget_rows:
        for row in budget_rows:
            icon, color = category_visual(
                row["category_name"],
                "expense",
            )
            with st.container(border=True):
                header_cols = st.columns([3, 2])
                with header_cols[0]:
                    st.markdown(
                        f'<span class="budget-category-icon" '
                        f'style="--category-color:{color}">'
                        f'{html.escape(icon)}</span> '
                        f'**{html.escape(row["category_name"])}**',
                        unsafe_allow_html=True,
                    )
                with header_cols[1]:
                    st.markdown(
                        f'<div class="budget-amounts">'
                        f'<strong>{format_money(row["spent"])}</strong>'
                        f' <span>/ {format_money(row["amount"])}</span>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                st.progress(min(max(row["percentage"] / 100, 0), 1))
                if row["percentage"] >= 100:
                    st.error(
                        f"Đã vượt ngân sách "
                        f"{format_money(-row['remaining'])}."
                    )
                elif row["percentage"] >= 80:
                    st.warning(
                        f"Sắp chạm hạn mức · còn "
                        f"{format_money(row['remaining'])}."
                    )
                else:
                    st.caption(
                        f"Đã dùng {row['percentage']:.1f}% · còn "
                        f"{format_money(row['remaining'])}"
                    )
    elif budget_loaded:
        show_empty_state(
            "Chưa thiết lập ngân sách",
            "Bạn có thể tạo hạn mức theo danh mục trong mục Ngân sách.",
            icon="WalletOutlined",
        )
    else:
        st.info("Đăng nhập để theo dõi ngân sách theo danh mục.")

    _show_recent_transactions(transactions, categories)
