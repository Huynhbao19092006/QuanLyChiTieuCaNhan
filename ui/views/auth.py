"""Trang đăng nhập và đăng ký Sliding Sign In / Sign Up."""

import streamlit as st

from api_client import (
    register as api_register,
    login as api_login,
    get_current_user,
    logout as api_logout,
    request_password_reset_api,
    confirm_password_reset_api,
)
from components.auth_sliding import auth_sliding
from ui.helpers import get_api_error
from ui.notifications import queue_notification, show_notification


AUTH_MODES = {"Đăng nhập": "login", "Đăng ký": "register"}


def show_auth_page():
    reset_token = str(st.query_params.get("reset_token", "")).strip()
    if reset_token:
        _show_password_reset_form(reset_token)
        return

    if st.session_state.get("auth_mode") not in ("login", "register"):
        st.session_state.auth_mode = "login"

    error = st.session_state.pop("_auth_component_error", "")
    result = auth_sliding(
        mode=st.session_state.auth_mode,
        error=error,
        key="auth_sliding",
    )

    if not isinstance(result, dict):
        return

    nonce = str(result.get("nonce", ""))
    action = str(result.get("action", "")).strip()
    if not nonce or not action:
        return
    if st.session_state.get("_auth_component_last_nonce") == nonce:
        return

    st.session_state._auth_component_last_nonce = nonce

    if action == "switch_register":
        st.session_state.auth_mode = "register"
        st.rerun()
    elif action == "switch_login":
        st.session_state.auth_mode = "login"
        st.rerun()
    elif action == "login":
        _handle_login_payload(result)
    elif action == "register":
        _handle_register_payload(result)
    elif action == "forgot_password":
        email = str(result.get("email", "")).strip()
        if email:
            success, message = request_password_reset_api(email)
            st.session_state._auth_component_error = get_api_error(message)
            if success:
                st.session_state._auth_component_error = (
                    "Nếu email tồn tại, hướng dẫn đặt lại mật khẩu đã được gửi."
                )
            st.rerun()


def _show_password_reset_form(reset_token):
    st.markdown(
        """
        <div style="max-width:480px;margin:80px auto;padding:28px;
                    border:1px solid #e2e8f3;border-radius:12px;background:white">
          <h2>Đặt lại mật khẩu</h2>
          <p>Nhập mật khẩu mới cho tài khoản của bạn.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("password_reset_confirm_form"):
        new_password = st.text_input(
            "Mật khẩu mới",
            type="password",
            help="Mật khẩu phải có từ 8 đến 128 ký tự.",
        )
        confirm_password = st.text_input(
            "Nhập lại mật khẩu mới",
            type="password",
        )
        submitted = st.form_submit_button("Đặt lại mật khẩu", type="primary")

    if submitted:
        if len(new_password) < 8 or len(new_password) > 128:
            st.error("Mật khẩu mới cần có từ 8 đến 128 ký tự.")
        elif new_password != confirm_password:
            st.error("Mật khẩu nhập lại không khớp.")
        else:
            success, message = confirm_password_reset_api(reset_token, new_password)
            if success:
                st.success(get_api_error(message))
                st.query_params.clear()
                st.session_state.auth_mode = "login"
            else:
                st.error(get_api_error(message))


def _handle_login_payload(payload):
    identifier = str(payload.get("identifier", "")).strip()
    password = str(payload.get("password", ""))

    if not identifier or not password:
        st.session_state._auth_component_error = (
            "Vui lòng nhập email/tên đăng nhập và mật khẩu."
        )
        st.rerun()
        return

    try:
        api_logout()
        success, message = api_login(identifier, password)
        if not success:
            st.session_state._auth_component_error = get_api_error(message)
            st.rerun()
            return

        current_user = get_current_user()
        if not current_user:
            api_logout()
            st.session_state.user = None
            st.session_state.logged_in = False
            st.session_state._auth_component_error = (
                "Không lấy được thông tin người dùng. Vui lòng thử lại."
            )
            st.rerun()
            return

        st.session_state.user = current_user
        st.session_state.logged_in = True
        st.session_state.active_page = "Tổng quan"
        st.session_state.sidebar_menu = "Tổng quan"
        queue_notification("success", "Đăng nhập thành công!")
        st.rerun()
    except Exception as error:
        st.session_state._auth_component_error = f"Không thể đăng nhập: {error}"
        st.rerun()


def _handle_register_payload(payload):
    username = str(payload.get("username", "")).strip()
    email = str(payload.get("email", "")).strip()
    password = str(payload.get("password", ""))
    confirm_password = str(payload.get("confirm_password", ""))

    if len(username) < 3:
        st.session_state._auth_component_error = (
            "Tên đăng nhập cần ít nhất 3 ký tự."
        )
    elif "@" not in email or "." not in email:
        st.session_state._auth_component_error = "Email không đúng định dạng."
    elif len(password) < 8:
        st.session_state._auth_component_error = (
            "Mật khẩu cần ít nhất 8 ký tự."
        )
    elif password != confirm_password:
        st.session_state._auth_component_error = (
            "Mật khẩu nhập lại không khớp."
        )
    else:
        try:
            success, result = api_register(username, email, password)
            if success:
                show_notification(
                    "success",
                    "Đăng ký thành công! Hãy đăng nhập.",
                    persist=True,
                )
                st.session_state.auth_mode = "login"
                st.rerun()
                return
            st.session_state._auth_component_error = get_api_error(result)
        except Exception as error:
            st.session_state._auth_component_error = (
                f"Không thể đăng ký: {error}"
            )

    st.rerun()
