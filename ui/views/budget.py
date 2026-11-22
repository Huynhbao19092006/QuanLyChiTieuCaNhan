"""Theo dõi ngân sách theo danh mục chi tiêu và tháng."""

import html
from datetime import date

import streamlit as st
import streamlit_antd_components as sac

from api_client import (
    create_budget_api,
    delete_budget_api,
    get_budgets_api,
    update_budget_api,
)
from services.budget_service import validate_budget_amount
from ui.components import show_empty_state
from ui.helpers import (
    budget_usage_rows,
    category_visual,
    format_money,
    get_api_error,
    load_data,
    show_page_title,
)
from ui.notifications import queue_notification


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
    month_col, year_col = st.columns([3, 1])
    with month_col:
        selected_month = sac.segmented(
            MONTH_NAMES,
            label="Tháng",
            index=today.month - 1,
            size="sm",
            color="#df527f",
            use_container_width=True,
            key="budget_month_antd",
        )
        month = MONTH_NAMES.index(selected_month) + 1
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

    budget_col, spent_col, remaining_col = st.columns(3)
    budget_col.metric("Tổng ngân sách", format_money(total_budget))
    spent_col.metric("Đã chi", format_money(total_spent))
    remaining_col.metric(
        "Còn lại",
        format_money(total_budget - total_spent),
    )

    st.subheader("Tiến độ theo danh mục")
    if usage_rows:
        for row in usage_rows:
            icon, color = category_visual(
                row["category_name"],
                "expense",
            )
            with st.container(border=True):
                name_col, amount_col = st.columns([1.2, 1])
                with name_col:
                    st.markdown(
                        f'<span class="budget-category-icon" '
                        f'style="--category-color:{color}">'
                        f'{html.escape(icon)}</span> '
                        f'**{html.escape(row["category_name"])}**',
                        unsafe_allow_html=True,
                    )
                with amount_col:
                    st.markdown(
                        f'<div class="budget-amounts">'
                        f'<strong>{format_money(row["spent"])}</strong>'
                        f' <span>/ {format_money(row["amount"])}</span>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                st.progress(min(row["percentage"] / 100, 1.0))
                if row["percentage"] > 100:
                    sac.alert(
                        label="Đã vượt ngân sách",
                        description=(
                            f"Vượt {format_money(-row['remaining'])}."
                        ),
                        color="error",
                        variant="light",
                        icon=sac.AntIcon("WarningOutlined"),
                        key=f"budget_usage_alert_{row['category_id']}",
                    )
                elif row["percentage"] >= 80:
                    sac.alert(
                        label="Sắp chạm hạn mức",
                        description=(
                            f"Còn {format_money(row['remaining'])}."
                        ),
                        color="warning",
                        variant="light",
                        icon=sac.AntIcon("ExclamationCircleOutlined"),
                        key=f"budget_usage_alert_{row['category_id']}",
                    )
                else:
                    sac.tags(
                        [
                            sac.Tag(
                                label=(
                                    f"Đã dùng {row['percentage']:.1f}%"
                                ),
                                icon=sac.AntIcon("CheckCircleOutlined"),
                                color="#df527f",
                            ),
                            sac.Tag(
                                label=(
                                    f"Còn {format_money(row['remaining'])}"
                                ),
                                color="green",
                            ),
                        ],
                        size="sm",
                        radius="lg",
                        key=f"budget_usage_tags_{row['category_id']}",
                    )
    else:
        show_empty_state(
            "Chưa có ngân sách tháng này",
            "Thêm hạn mức theo danh mục để theo dõi tiến độ chi tiêu.",
            icon="WalletOutlined",
        )

    expense_categories = [
        item for item in categories
        if item.category_type == "expense"
    ]
    budgets_by_category = {
        item["category_id"]: item
        for item in budgets
    }

    with st.expander(
        "Thêm hoặc cập nhật ngân sách",
        expanded=not budgets,
    ):
        if not expense_categories:
            show_empty_state(
                "Chưa có danh mục chi tiêu",
                "Tạo danh mục trước khi đặt ngân sách.",
                icon="TagsOutlined",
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
        with st.expander("Xóa ngân sách"):
            budget_map = {
                (
                    f"{item['category_name']} · "
                    f"{format_money(item['amount'])}"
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
