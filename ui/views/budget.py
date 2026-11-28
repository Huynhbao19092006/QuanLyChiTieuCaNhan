"""Theo dõi ngân sách theo danh mục chi tiêu và tháng."""

import html
from datetime import date

import streamlit as st
import pandas as pd
import streamlit_shadcn_ui as ui

from api_client import (
    create_budget_api,
    delete_budget_api,
    get_budgets_api,
    update_budget_api,
)
from services.budget_service import validate_budget_amount
from ui.helpers import (
    budget_usage_rows,
    get_api_error,
    load_data,
    show_page_title,
)
from ui.notifications import queue_notification
from ui.shadcn import empty, millions, money, palette, tone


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


def show_budget():
    show_page_title(
        "Ngân sách",
        "Đặt hạn mức theo danh mục và theo dõi chi tiêu từng tháng.",
    )

    if not st.session_state.get("access_token"):
        st.info("Đăng nhập để xem và quản lý ngân sách.")
        return

    transactions, categories = load_data()
    if (
        st.session_state.get("transaction_load_error")
        or st.session_state.get("category_load_error")
    ):
        return

    today = date.today()
    month_col, year_col, _ = st.columns([1, 1, 2.2])
    with month_col:
        month = st.selectbox(
            "Tháng",
            options=range(1, 13),
            index=today.month - 1,
            format_func=lambda value: MONTH_NAMES[value - 1],
            key="budget_month",
        )
    with year_col:
        years = list(range(today.year - 5, today.year + 2))
        year = st.selectbox(
            "Năm",
            options=years,
            index=years.index(today.year),
            key="budget_year",
        )

    success, result = get_budgets_api(year, month)
    if not success:
        st.error(get_api_error(result))
        return

    budgets = result
    usage_rows = budget_usage_rows(
        budgets,
        transactions,
        year,
        month,
    )
    total_budget = sum(
        (row["amount"] for row in usage_rows),
        start=0,
    )
    total_spent = sum(
        (row["spent"] for row in usage_rows),
        start=0,
    )

    over_count = sum(row["percentage"] > 100 for row in usage_rows)
    used_pct = float(total_spent / total_budget * 100) if total_budget else 0
    metric_cols = st.columns(4)
    with metric_cols[0]:
        ui.metric_card("Tổng ngân sách", money(total_budget),
                       description=f"{len(usage_rows)} danh mục có hạn mức", key="bud_m_total")
    with metric_cols[1]:
        ui.metric_card("Đã chi", money(total_spent),
                       description=f"Đã dùng {used_pct:.0f}% tổng hạn mức", key="bud_m_spent")
    with metric_cols[2]:
        ui.metric_card("Còn lại", money(total_budget - total_spent),
                       description=f"{MONTH_NAMES[month - 1]}/{year}", key="bud_m_left")
    with metric_cols[3]:
        ui.metric_card("Vượt hạn mức", f"{over_count} danh mục",
                       description="Cần điều chỉnh chi tiêu" if over_count else "Tất cả trong hạn mức",
                       key="bud_m_over")

    expense_categories = [
        item for item in categories
        if item.category_type == "expense"
    ]
    budgets_by_category = {
        item["category_id"]: item
        for item in budgets
    }

    progress_col, form_col = st.columns([1.7, 1], gap="medium")
    with progress_col:
        _render_progress(usage_rows, month, year)
    with form_col:
        _render_budget_forms(
            budgets,
            budgets_by_category,
            expense_categories,
            year,
            month,
        )


def _render_progress(usage_rows, month, year):
    """Biểu đồ hạn mức – đã chi và thanh tiến độ từng danh mục."""
    if not usage_rows:
        with st.container(border=True, key="card-bud-empty"):
            empty(
                "Chưa có ngân sách tháng này",
                "Thêm hạn mức theo danh mục ở khung bên phải để theo dõi tiến độ.",
                key="bud_empty",
            )
        return

    rows = sorted(usage_rows, key=lambda r: -r["percentage"])
    chart_df = pd.DataFrame([
        {
            "Danh mục": row["category_name"],
            "Hạn mức": millions(row["amount"]),
            "Đã chi": millions(row["spent"]),
        }
        for row in rows
    ])
    with palette("balance", "budget"):
        ui.bar_chart(
            chart_df,
            x="Danh mục",
            y={"Hạn mức": "Hạn mức", "Đã chi": "Đã chi"},
            title="Hạn mức và số đã chi",
            description=f"{MONTH_NAMES[month - 1]}/{year}, đơn vị triệu đồng",
            key="bud_chart",
        )

    with st.container(border=True, key="card-bud-progress"):
        st.markdown('<div class="section-head"><h3>Tiến độ theo danh mục</h3>'
                    '<p>Xếp theo mức sử dụng cao nhất</p></div>', unsafe_allow_html=True)
        for row in rows:
            pct = row["percentage"]
            if pct > 100:
                level, status = "danger", f"Vượt {money(-row['remaining'])}"
            elif pct >= 80:
                level, status = "warning", f"Sắp chạm hạn mức, còn {money(row['remaining'])}"
            else:
                level, status = "primary", f"Còn {money(row['remaining'])}"
            with tone(level, f"bud_{row['id']}"):
                ui.progress(
                    min(pct, 100),
                    label=f"{row['category_name']}: {money(row['spent'])} / {money(row['amount'])}",
                    show_value=True,
                    key=f"bud_prog_{row['id']}",
                )
            st.markdown(f'<p class="progress-note progress-note--{level}">{html.escape(status)}</p>',
                        unsafe_allow_html=True)


def _render_budget_forms(budgets, budgets_by_category, expense_categories, year, month):
    """Khung đặt/cập nhật và khung xóa ngân sách (cột bên phải)."""

    with st.container(border=True, key="card-bud-add"):
        st.markdown('<div class="section-head"><h3>Đặt hạn mức</h3>'
                    f'<p>Áp dụng cho {MONTH_NAMES[month - 1].lower()}/{year}</p></div>',
                    unsafe_allow_html=True)
        if not expense_categories:
            empty(
                "Chưa có danh mục chi tiêu",
                "Tạo danh mục trước khi đặt ngân sách.",
                key="bud_no_category",
            )
        else:
            category_map = {
                f"{item.name} (#{item.id})": item
                for item in expense_categories
            }
            selected_label = st.selectbox(
                "Danh mục chi tiêu",
                list(category_map),
                key="budget_category_select",
            )
            selected_category = category_map[selected_label]
            existing_budget = budgets_by_category.get(
                selected_category.id
            )
            default_amount = (
                float(existing_budget["amount"])
                if existing_budget
                else None
            )

            with st.form(
                f"budget_form_{year}_{month}_{selected_category.id}"
            ):
                amount = st.number_input(
                    "Hạn mức tháng này (VNĐ)",
                    min_value=0.0,
                    value=default_amount,
                    step=10000.0,
                    placeholder="0",
                )
                submitted = st.form_submit_button(
                    (
                        "Cập nhật ngân sách"
                        if existing_budget
                        else "Lưu ngân sách"
                    ),
                    type="primary",
                    width="stretch",
                )

            if submitted:
                valid, message = validate_budget_amount(amount)
                if not valid:
                    st.error(message)
                elif existing_budget:
                    saved, response = update_budget_api(
                        existing_budget["id"],
                        amount,
                    )
                    if saved:
                        queue_notification(
                            "success",
                            "Cập nhật ngân sách thành công!",
                        )
                        st.rerun()
                    else:
                        st.error(get_api_error(response))
                else:
                    saved, response = create_budget_api(
                        selected_category.id,
                        amount,
                        year,
                        month,
                    )
                    if saved:
                        queue_notification(
                            "success",
                            "Thêm ngân sách thành công!",
                        )
                        st.rerun()
                    else:
                        st.error(get_api_error(response))

    if budgets:
        with st.container(border=True, key="card-bud-delete"):
            st.markdown('<div class="section-head"><h3>Xóa hạn mức</h3></div>',
                        unsafe_allow_html=True)
            budget_map = {
                (
                    f"{item['category_name']} · "
                    f"{money(item['amount'])}"
                ): item
                for item in budgets
            }
            selected_budget_label = st.selectbox(
                "Chọn hạn mức cần xóa",
                list(budget_map),
                key="delete_budget_select",
            )
            selected_budget = budget_map[selected_budget_label]
            confirm_delete = st.checkbox(
                "Tôi xác nhận muốn xóa hạn mức này.",
                key="confirm_delete_budget",
            )
            if st.button(
                "Xóa ngân sách",
                disabled=not confirm_delete,
            ):
                deleted, response = delete_budget_api(
                    selected_budget["id"]
                )
                if deleted:
                    queue_notification(
                        "success",
                        "Xóa ngân sách thành công!",
                    )
                    st.rerun()
                else:
                    st.error(get_api_error(response))
