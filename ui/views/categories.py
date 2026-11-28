"""Quản lý danh mục thu nhập và chi tiêu."""

import html
from collections import Counter

import pandas as pd
import streamlit as st
import streamlit_shadcn_ui as ui

from api_client import (
    create_category_api,
    delete_category_api,
    update_category_api,
)
from ui.helpers import (
    category_label,
    category_visual,
    get_api_error,
    load_data,
    show_page_title,
)
from ui.icons import icon
from ui.shadcn import empty, millions, money, palette
from ui.notifications import queue_notification


def _category_cards(categories, transaction_counts, transaction_totals):
    columns = st.columns(2)
    for index, category in enumerate(categories):
        icon_name, color = category_visual(category.name, category.category_type)
        count = transaction_counts.get(category.id, 0)
        total = transaction_totals.get(category.id, 0)
        with columns[index % len(columns)]:
            st.markdown(
                f"""
                <div class="category-card" style="--category-color:{color}">
                    <span class="category-icon">{icon(icon_name, 20)}</span>
                    <span class="category-card-copy">
                        <strong>{html.escape(category.name)}</strong>
                        <small>{count} giao dịch</small>
                    </span>
                    <span class="category-card-total">{money(total)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )


def show_categories():
    show_page_title(
        "Danh mục",
        "Tạo và quản lý các nhóm thu nhập, chi tiêu.",
    )

    transactions, categories = load_data()
    category_load_error = st.session_state.get("category_load_error")
    transaction_load_error = st.session_state.get(
        "transaction_load_error"
    )
    transaction_counts = Counter(
        item.category_id
        for item in transactions
    )
    expense_categories = [
        item for item in categories
        if item.category_type == "expense"
    ]
    income_categories = [
        item for item in categories
        if item.category_type == "income"
    ]

    transaction_totals = {}
    for item in transactions:
        transaction_totals[item.category_id] = (
            transaction_totals.get(item.category_id, 0) + item.amount
        )

    metric_cols = st.columns(3)
    with metric_cols[0]:
        ui.metric_card("Tổng danh mục", str(len(categories)),
                       description="Thu nhập và chi tiêu", key="cat_m_total")
    with metric_cols[1]:
        ui.metric_card("Danh mục chi tiêu", str(len(expense_categories)),
                       description="Dùng để phân loại khoản chi", key="cat_m_expense")
    with metric_cols[2]:
        ui.metric_card("Danh mục thu nhập", str(len(income_categories)),
                       description="Dùng để ghi nhận khoản thu", key="cat_m_income")

    list_col, form_col = st.columns([1.7, 1], gap="medium")

    with list_col, st.container(border=True, key="card-cat-list"):
        st.markdown('<div class="section-head"><h3>Danh sách danh mục</h3>'
                    '<p>Số giao dịch và tổng tiền theo từng danh mục</p></div>',
                    unsafe_allow_html=True)
        if category_load_error:
            st.error(category_load_error)
        else:
            active_category_type = ui.tabs(
                ["Chi tiêu", "Thu nhập"],
                value="Chi tiêu",
                key="category_type_tabs",
            )
            shown = expense_categories if active_category_type == "Chi tiêu" else income_categories
            if shown:
                _category_cards(shown, transaction_counts, transaction_totals)
                shares = sorted(
                    ((c.name, transaction_totals.get(c.id, 0)) for c in shown),
                    key=lambda kv: -kv[1],
                )
                shares = [(name, value) for name, value in shares if value > 0][:5]
                if shares:
                    with palette("category", "cat"):
                        ui.pie_chart(
                            pd.DataFrame({
                                "Danh mục": [name for name, _ in shares],
                                "Triệu đồng": [millions(value) for _, value in shares],
                            }),
                            names="Danh mục",
                            values="Triệu đồng",
                            donut=True,
                            title=f"Tỷ trọng {active_category_type.lower()} theo danh mục",
                            description="5 danh mục lớn nhất, đơn vị triệu đồng",
                            key="cat_pie",
                        )
            else:
                empty(
                    f"Chưa có danh mục {active_category_type.lower()}",
                    "Tạo danh mục ở khung bên phải.",
                    key="cat_empty",
                )

    with form_col:
        _render_category_forms(
            categories,
            transactions,
            category_load_error,
            transaction_load_error,
        )


def _render_category_forms(
    categories,
    transactions,
    category_load_error,
    transaction_load_error,
):
    """Khung thêm mới và khung sửa/xóa danh mục (cột bên phải)."""
    with st.container(border=True, key="card-cat-add"):
        st.markdown('<div class="section-head"><h3>Thêm danh mục</h3>'
                    '<p>Danh mục thu và chi được tách riêng</p></div>',
                    unsafe_allow_html=True)
        category_type_label = ui.tabs(
            ["Chi tiêu", "Thu nhập"],
            value="Chi tiêu",
            key="add_category_type",
        )
        category_type = (
            "expense"
            if category_type_label == "Chi tiêu"
            else "income"
        )
        with st.form("add_category_form"):
            name = st.text_input(
                "Tên danh mục",
                placeholder="Ví dụ: Ăn uống, Lương, Di chuyển",
            )
            submitted = st.form_submit_button(
                "Thêm danh mục",
                type="primary",
                width="stretch",
            )

        if submitted:
            if category_load_error:
                st.error("Không thể thêm khi danh mục chưa tải được.")
            elif not name.strip():
                st.error("Vui lòng nhập tên danh mục.")
            elif any(
                item.name.strip().casefold() == name.strip().casefold()
                and item.category_type == category_type
                for item in categories
            ):
                st.error("Danh mục này đã tồn tại.")
            else:
                success, result = create_category_api(
                    name.strip(),
                    category_type,
                )
                if success:
                    queue_notification(
                        "success",
                        "Thêm danh mục thành công!",
                    )
                    st.rerun()
                else:
                    st.error(get_api_error(result))

    if not categories or category_load_error:
        return

    category_map = {
        category_label(item): item
        for item in categories
    }

    with st.container(border=True, key="card-cat-edit"):
        st.markdown('<div class="section-head"><h3>Sửa hoặc xóa</h3>'
                    '<p>Chọn danh mục cần thay đổi</p></div>',
                    unsafe_allow_html=True)
        selected_label = st.selectbox(
            "Chọn danh mục",
            list(category_map),
            key="manage_category_select",
        )
        selected_category = category_map[selected_label]
        edited_type_label = ui.tabs(
            ["Chi tiêu", "Thu nhập"],
            value=(
                "Chi tiêu"
                if selected_category.category_type == "expense"
                else "Thu nhập"
            ),
            key=f"edit_category_type_{selected_category.id}",
        )
        edited_type = (
            "expense"
            if edited_type_label == "Chi tiêu"
            else "income"
        )

        with st.form("edit_category_form"):
            edited_name = st.text_input(
                "Tên danh mục",
                value=selected_category.name,
            )
            save_category = st.form_submit_button(
                "Lưu thay đổi",
                type="primary",
            )

        if save_category:
            if not edited_name.strip():
                st.error("Vui lòng nhập tên danh mục.")
            elif (
                edited_type != selected_category.category_type
                and transaction_load_error
            ):
                st.error(
                    "Không thể đổi loại khi giao dịch chưa tải được."
                )
            elif (
                edited_type != selected_category.category_type
                and any(
                    item.category_id == selected_category.id
                    for item in transactions
                )
            ):
                st.error(
                    "Không thể đổi loại danh mục đang được giao dịch sử dụng."
                )
            elif any(
                item.id != selected_category.id
                and item.name.strip().casefold()
                == edited_name.strip().casefold()
                and item.category_type == edited_type
                for item in categories
            ):
                st.error("Danh mục này đã tồn tại.")
            else:
                success, result = update_category_api(
                    selected_category.id,
                    edited_name.strip(),
                    edited_type,
                )
                if success:
                    queue_notification(
                        "success",
                        "Cập nhật danh mục thành công!",
                    )
                    st.rerun()
                else:
                    st.error(get_api_error(result))

        st.divider()
        confirm_delete = st.checkbox(
            "Tôi xác nhận muốn xóa danh mục này.",
            key="confirm_delete_category",
        )

        if st.button(
            "Xóa danh mục",
            disabled=not confirm_delete,
        ):
            success, result = delete_category_api(
                selected_category.id
            )
            if success:
                queue_notification(
                    "success",
                    "Xóa danh mục thành công!",
                )
                st.rerun()
            else:
                st.error(get_api_error(result))
