"""Trang đăng nhập và đăng ký."""

import time
import streamlit as st

from api_client import (
    register as api_register,
    login as api_login,
    get_current_user,
    logout as api_logout,
)
from components.auth_lamp import auth_lamp
from ui.helpers import get_api_error
from ui.notifications import queue_notification, show_notification


def show_auth_page():
    if "auth_lamp_on" not in st.session_state:
        st.session_state.auth_lamp_on = False
    if "auth_mode" not in st.session_state:
        st.session_state.auth_mode = "login"
    if "auth_closing" not in st.session_state:
        st.session_state.auth_closing = False
    if st.session_state.auth_mode not in ("login", "register"):
        st.session_state.auth_mode = "login"

    component_value = auth_lamp(
        lamp_on=bool(st.session_state.auth_lamp_on),
        key="auth_lamp",
    )

    if isinstance(component_value, dict):
        selected_lamp_on = component_value.get("lamp_on")
        if isinstance(selected_lamp_on, bool):
            previous_lamp_on = st.session_state.auth_lamp_on
            st.session_state.auth_lamp_on = selected_lamp_on
            if selected_lamp_on != previous_lamp_on:
                if not selected_lamp_on:
                    st.session_state.auth_mode = "login"
                    st.session_state.auth_closing = True
                else:
                    st.rerun()

    if not st.session_state.auth_lamp_on and not st.session_state.auth_closing:
        return

    if st.session_state.auth_closing:
        panel_key = "auth_form_panel_closing"
    else:
        panel_key = "auth_form_panel"

    with st.container(border=True, key=panel_key):
        st.markdown(
            """
            <div class="auth-brand">
                <span class="auth-brand-mark">₫</span>
                <span>
                    <strong>Quản lý chi tiêu cá nhân</strong>
                    <small>Tài chính rõ ràng · Cuộc sống chủ động</small>
                </span>
            </div>
            <div class="auth-form-transition auth-mode-enter"></div>
            """,
            unsafe_allow_html=True,
        )

        if st.session_state.auth_mode == "login":
            _show_login_form()
        else:
            _show_register_form()

    if st.session_state.auth_closing:
        time.sleep(0.65)
        st.session_state.auth_closing = False
        st.rerun()


def _show_login_form():
    st.subheader("Welcome back")
    st.caption("Sign in để tiếp tục quản lý tài chính.")

    username = st.text_input(
        "Tên đăng nhập",
        key="login_username",
        placeholder="Nhập tên đăng nhập",
    )
    password = st.text_input(
        "Mật khẩu",
        type="password",
        key="login_password",
        placeholder="Nhập mật khẩu",
    )

    if st.button(
        "Sign In",
        type="primary",
        width="stretch",
        key="auth_submit_login",
    ):
        if not username.strip() or not password:
            st.warning("Vui lòng nhập tên đăng nhập và mật khẩu.")
        else:
            try:
                api_logout()
                success, message = api_login(
                    username.strip(),
                    password,
                )

                if success:
                    current_user = get_current_user()

                    if current_user:
                        st.session_state.user = current_user
                        st.session_state.logged_in = True
                        queue_notification(
                            "success",
                            "Đăng nhập thành công!",
                        )
                        st.rerun()
                    else:
                        api_logout()
                        st.session_state.user = None
                        st.session_state.logged_in = False
                        st.error(
                            "Không lấy được thông tin người dùng. "
                            "Vui lòng thử lại."
                        )
                else:
                    st.error(get_api_error(message))

            except Exception as error:
                st.error(f"Không thể đăng nhập: {error}")

    switch_cols = st.columns([1, 1])
    with switch_cols[0]:
        st.caption("New here?")
    with switch_cols[1]:
        if st.button(
            "Sign Up",
            width="stretch",
            key="auth_switch_register",
        ):
            st.session_state.auth_mode = "register"
            st.rerun()


def _show_register_form():
    st.subheader("Create account")
    st.caption("Sign up để bắt đầu sử dụng hệ thống.")

    new_username = st.text_input(
        "Tên đăng nhập",
        key="register_username",
        placeholder="Nhập tên đăng nhập",
    )
    new_email = st.text_input(
        "Email",
        key="register_email",
        placeholder="Nhập email",
    )
    new_password = st.text_input(
        "Mật khẩu",
        type="password",
        key="register_password",
        placeholder="Tạo mật khẩu",
    )
    confirm_password = st.text_input(
        "Xác nhận mật khẩu",
        type="password",
        key="confirm_password",
        placeholder="Nhập lại mật khẩu",
    )

    if st.button(
        "Sign Up",
        type="primary",
        width="stretch",
        key="auth_submit_register",
    ):
        if not new_username.strip():
            st.error("Vui lòng nhập tên đăng nhập.")
        elif not new_email.strip():
            st.error("Vui lòng nhập email.")
        elif "@" not in new_email or "." not in new_email:
            st.error("Email không đúng định dạng.")
        elif not new_password:
            st.error("Vui lòng nhập mật khẩu.")
        elif len(new_password) < 8:
            st.error("Mật khẩu nên có ít nhất 8 ký tự.")
        elif new_password != confirm_password:
            st.error("Mật khẩu xác nhận không khớp.")
        else:
            try:
                success, result = api_register(
                    new_username.strip(),
                    new_email.strip(),
                    new_password,
                )

                if success:
                    show_notification(
                        "success",
                        "Đăng ký tài khoản thành công!",
                    )
                    st.info("Bạn có thể chuyển sang tab Đăng nhập.")
                else:
                    st.error(get_api_error(result))

            except Exception as error:
                st.error(f"Không thể đăng ký: {error}")

    if st.button(
        "Back to Sign In",
        width="stretch",
        key="auth_switch_login",
    ):
        st.session_state.auth_mode = "login"
        st.rerun()
