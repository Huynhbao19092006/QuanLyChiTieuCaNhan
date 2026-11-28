"""Ant Design navigation and page routing after sign-in."""

import html

import streamlit as st
import streamlit_antd_components as sac

from api_client import logout as api_logout
from ui.components import avatar_content, current_avatar_data
from ui.helpers import get_user_value
from ui.views.categories import show_categories
from ui.views.dashboard import show_dashboard
from ui.views.budget import show_budget
from ui.views.export import show_export
from ui.views.profile import show_profile
from ui.views.statistics import show_statistics
from ui.views.transactions import show_transactions


MENU_ITEMS = [
    sac.MenuItem(
        "Tổng quan",
        icon=sac.AntIcon("AppstoreOutlined", color="#77738a"),
    ),
    sac.MenuItem(
        "Giao dịch",
        icon=sac.AntIcon("SwapOutlined", color="#77738a"),
    ),
    sac.MenuItem(
        "Danh mục",
        icon=sac.AntIcon("TagsOutlined", color="#77738a"),
    ),
    sac.MenuItem(
        "Ngân sách",
        icon=sac.AntIcon("WalletOutlined", color="#77738a"),
    ),
    sac.MenuItem(
        "Thống kê",
        icon=sac.AntIcon("BarChartOutlined", color="#77738a"),
    ),
    sac.MenuItem(
        "Xuất dữ liệu",
        icon=sac.AntIcon("DownloadOutlined", color="#77738a"),
    ),
    sac.MenuItem(
        "Hồ sơ cá nhân",
        icon=sac.AntIcon("UserOutlined", color="#77738a"),
    ),
]


def show_main_app():
    username = get_user_value("username") or "Người dùng"
    safe_username = html.escape(str(username))
    avatar_data = current_avatar_data(
        get_user_value("id"),
        bool(get_user_value("has_avatar")),
    )
    safe_avatar = avatar_content(username, avatar_data)

    with st.sidebar:
        st.markdown(
            """
            <div class="brand-lockup">
                <span class="brand-mark">₫</span>
                <span>
                    <strong>Chi tiêu cá nhân</strong>
                    <small>Sổ thu chi của bạn</small>
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.divider()
        menu_labels = [item.label for item in MENU_ITEMS]
        current_page = st.session_state.get("active_page", "Tổng quan")
        if current_page not in menu_labels:
            current_page = "Tổng quan"
            st.session_state["active_page"] = current_page

        if st.session_state.get("sidebar_menu") not in menu_labels:
            st.session_state["sidebar_menu"] = current_page

        menu = sac.menu(
            items=MENU_ITEMS,
            index=menu_labels.index(current_page),
            variant="light",
            color="#5b8cff",
            size="md",
            indent=16,
            key="sidebar_menu",
        )

        st.divider()
        st.markdown(
            f"""
            <div class="sidebar-account">
                <span class="sidebar-avatar">{safe_avatar}</span>
                <span>
                    <strong>{safe_username}</strong>
                    <small>Tài khoản cá nhân</small>
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.write("")

        if st.button("Đăng xuất", width="stretch"):
            api_logout()
            st.session_state.user = None
            st.session_state.logged_in = False
            st.session_state.access_token = None
            st.session_state.active_page = "Tổng quan"
            st.rerun()

    active_page = menu if menu in menu_labels else current_page
    st.session_state["active_page"] = active_page
    safe_page = html.escape(str(active_page))
    previous_page = st.session_state.get("_last_rendered_page")
    page_changed = previous_page != active_page
    st.session_state["_last_rendered_page"] = active_page
    st.markdown(
        f"""
        <header class="app-topbar">
            <div class="topbar-breadcrumb">
                <span>Chi tiêu cá nhân</span>
                <span class="sep">/</span>
                <strong>{safe_page}</strong>
            </div>
            <div class="topbar-user">
                <span class="topbar-avatar">{safe_avatar}</span>
                <span>{safe_username}</span>
            </div>
        </header>
        """,
        unsafe_allow_html=True,
    )

    with st.container(key="route_content"):
        if page_changed:
            st.markdown(
                '<span class="route-transition-marker" aria-hidden="true"></span>',
                unsafe_allow_html=True,
            )
        if active_page == "Tổng quan":
            show_dashboard()
        elif active_page == "Giao dịch":
            show_transactions()
        elif active_page == "Thu nhập":
            show_transactions("income")
        elif active_page == "Danh mục":
            show_categories()
        elif active_page == "Ngân sách":
            show_budget()
        elif active_page == "Thống kê":
            show_statistics()
        elif active_page == "Xuất dữ liệu":
            show_export()
        elif active_page == "Hồ sơ cá nhân":
            show_profile()
