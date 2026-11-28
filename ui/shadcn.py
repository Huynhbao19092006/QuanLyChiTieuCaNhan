"""Tiện ích hiển thị dùng thư viện streamlit-shadcn-ui.

- shadcn-ui (https://ui.shadcn.com) cung cấp card, biểu đồ, bảng, badge, alert...
- Màu sắc được ghi đè qua CSS biến (--primary, --chart-1..5) trong styles/style.css.
- Bọc component trong st.container(key="pal-..."/"tone-...") để đổi bảng màu
  cho riêng biểu đồ/thanh tiến độ đó.
"""

from contextlib import contextmanager

import pandas as pd
import streamlit as st
import streamlit_shadcn_ui as ui


def money(value):
    """Định dạng tiền kiểu Việt Nam: 1.250.000 đ."""
    try:
        return f"{float(value):,.0f} đ".replace(",", ".")
    except (TypeError, ValueError):
        return "0 đ"


def millions(value):
    """Đổi sang đơn vị triệu đồng (dùng cho trục biểu đồ)."""
    return round(float(value) / 1_000_000, 2)


@contextmanager
def palette(name, key):
    """Đổi bảng màu biểu đồ: name in {'cashflow', 'category', 'balance', 'trend'}."""
    with st.container(key=f"pal-{name}-{key}"):
        yield


@contextmanager
def tone(name, key):
    """Đổi màu chủ đạo (thanh tiến độ, nút): name in {'danger','warning','success'}."""
    with st.container(key=f"tone-{name}-{key}"):
        yield


def section(title, description=None, key=None):
    """Khung card có tiêu đề, dùng để nhóm nội dung."""
    container = st.container(border=True, key=f"card-{key}" if key else None)
    with container:
        st.markdown(
            f"""
            <div class="section-head">
                <h3>{title}</h3>
                {f'<p>{description}</p>' if description else ''}
            </div>
            """,
            unsafe_allow_html=True,
        )
    return container


def page_header(title, description):
    st.markdown(
        f"""
        <header class="page-heading">
            <h1>{title}</h1>
            <p>{description}</p>
        </header>
        """,
        unsafe_allow_html=True,
    )


def empty(title, description, key):
    ui.alert(title, description, key=key)


def records_table(rows, columns, key, max_height=None):
    """Bảng shadcn từ list[dict]; columns = [(key, label, align)]."""
    if not rows:
        return
    ui.table(
        pd.DataFrame(rows),
        columns=[ui.TableColumn(c, label, align) for c, label, align in columns],
        key=key,
        max_height=max_height,
    )
