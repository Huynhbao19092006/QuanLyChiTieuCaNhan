"""Quản lý danh mục thu nhập và chi tiêu."""

import html
from collections import Counter

import streamlit as st
import streamlit_antd_components as sac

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
from ui.components import show_empty_state
from ui.notifications import queue_notification


def _category_cards(categories, transaction_counts):
    columns = st.columns(3)
    for index, category in enumerate(categories):
        icon, color = category_visual(
            category.name,
            category.category_type,
        )
        category_type = (
            "THU NHẬP"
            if category.category_type == "income"
            else "CHI TIÊU"
        )
        with columns[index % len(columns)]:
            st.markdown(
                f"""
                <div class="category-card"
                    style="--category-color:{color}">
                    <span class="category-icon">
                        {html.escape(icon)}
                    </span>
                    <span class="category-card-copy">
                        <small>{category_type}</small>
                        <strong>{html.escape(category.name)}</strong>
                        <span>
                            {transaction_counts.get(category.id, 0)}
                            giao dịch
                        </span>
                    </span>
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

    sac.tags(
        [
            sac.Tag(
                label=f"Chi tiêu · {len(expense_categories)}",
                icon=sac.AntIcon("TagsOutlined"),
                color="#df527f",
            ),
            sac.Tag(
                label=f"Thu nhập · {len(income_categories)}",
                icon=sac.AntIcon("RiseOutlined"),
                color="#d79c32",
            ),
        ],
        size="md",
        radius="lg",
    )

    if category_load_error:
        st.error(category_load_error)
    else:
        active_category_type = sac.tabs(
            ["Chi tiêu", "Thu nhập"],
            index=0,
            variant="outline",
            color="#df527f",
            use_container_width=True,
            key="category_type_tabs_antd",
        )
        if active_category_type == "Chi tiêu":
            st.subheader("Danh mục chi tiêu")
            if expense_categories:
                _category_cards(expense_categories, transaction_counts)
            else:
                show_empty_state(
                    "Chưa có danh mục chi tiêu",
                    "Tạo danh mục để phân loại khoản chi.",
                    icon="TagsOutlined",
                )
        else:
            st.subheader("Danh mục thu nhập")
            if income_categories:
                _category_cards(income_categories, transaction_counts)
            else:
                show_empty_state(
                    "Chưa có danh mục thu nhập",
                    "Tạo danh mục để ghi nhận các khoản thu.",
                    icon="RiseOutlined",
                )

    with st.expander(
        "Thêm danh mục",
        expanded=not categories and not category_load_error,
    ):
        category_type_label = sac.segmented(
            ["Chi tiêu", "Thu nhập"],
            index=0,
            label="Loại danh mục",
            size="sm",
            color="#df527f",
            key="add_category_type_antd",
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

    with st.expander("Chỉnh sửa hoặc xóa danh mục"):
        selected_label = st.selectbox(
            "Chọn danh mục",
            list(category_map),
            key="manage_category_select",
        )
        selected_category = category_map[selected_label]
        edited_type_label = sac.segmented(
            ["Chi tiêu", "Thu nhập"],
            index=(
                0
                if selected_category.category_type == "expense"
                else 1
            ),
            label="Loại danh mục",
            size="sm",
            color="#df527f",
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
