"""Ant Design navigation and page routing after sign-in."""

import html

import streamlit as st
import streamlit_antd_components as sac

from api_client import logout as api_logout
from ui.components import avatar_initials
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
        "Giao dịch",
        icon=sac.AntIcon("SwapOutlined", color="#e85d87"),
    ),
    sac.MenuItem(
        "Danh mục",
        icon=sac.AntIcon("TagsOutlined", color="#e85d87"),
    ),
    sac.MenuItem(
        "Thu nhập",
        icon=sac.AntIcon("RiseOutlined", color="#e85d87"),
    ),
    sac.MenuItem(
        "Tổng quan",
        icon=sac.AntIcon("AppstoreOutlined", color="#e85d87"),
    ),
    sac.MenuItem(
        "Ngân sách",
        icon=sac.AntIcon("WalletOutlined", color="#e85d87"),
    ),
    sac.MenuItem(
        "Thống kê",
        icon=sac.AntIcon("BarChartOutlined", color="#e85d87"),
    ),
    sac.MenuItem(
        "Xuất dữ liệu",
        icon=sac.AntIcon("DownloadOutlined", color="#e85d87"),
    ),
    sac.MenuItem(
        "Hồ sơ cá nhân",
        icon=sac.AntIcon("UserOutlined", color="#e85d87"),
    ),
]


def show_main_app():
    username = get_user_value("username") or "Người dùng"
    safe_username = html.escape(str(username))
    safe_avatar = avatar_initials(username)

    with st.sidebar:
        st.markdown(
            """
            <div class="brand-lockup">
                <span class="brand-mark">₫</span>
                <span>
                    <strong>Chi tiêu cá nhân</strong>
                    <small>QUẢN LÝ TÀI CHÍNH</small>
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.divider()
        current_page = st.session_state.get(
            "desktop_navigation",
            st.session_state.get("main_navigation", "Tổng quan"),
        )
        menu = sac.menu(
            items=MENU_ITEMS,
            index=next(
                (
                    index
                    for index, item in enumerate(MENU_ITEMS)
                    if item.label == current_page
                ),
                0,
            ),
            variant="light",
            color="#e85d87",
            size="md",
            indent=16,
            key="desktop_navigation",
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
            st.rerun()

    active_page = menu or current_page
    safe_page = html.escape(str(active_page))
    st.markdown(
        f"""
        <header class="app-topbar">
            <div class="topbar-context">
                <span>QUẢN LÝ TÀI CHÍNH</span>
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
