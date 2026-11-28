"""Hồ sơ cá nhân."""

import html
import re

import streamlit as st
import streamlit_shadcn_ui as ui

from api_client import (
    delete_avatar_api,
    update_avatar_api,
    update_profile_api,
    change_password_api,
    logout as api_logout,
)
from ui.components import (
    avatar_content,
    current_avatar_data,
)
from ui.helpers import get_api_error, get_user_value, show_page_title
from ui.notifications import queue_notification, show_notification
from ui.shadcn import records_table


def show_profile():
    show_page_title(
        "Hồ sơ cá nhân",
        "Quản lý thông tin tài khoản và bảo mật đăng nhập.",
    )

    username = get_user_value("username") or "Chưa xác định"
    email = get_user_value("email") or ""
    user_id = get_user_value("id")
    avatar_data = current_avatar_data(
        user_id,
        bool(get_user_value("has_avatar")),
    )
    safe_avatar = avatar_content(username, avatar_data)
    if st.session_state.pop("_clear_profile_avatar_upload", False):
        st.session_state.pop("profile_avatar_upload", None)

    info_col, settings_col = st.columns([1, 1.7], gap="medium")

    with info_col, st.container(border=True, key="card-profile-summary"):
        st.markdown(
            f"""
            <div class="profile-cover"></div>
            <div class="profile-summary">
                <div class="profile-avatar">{safe_avatar}</div>
                <h2>{html.escape(str(username))}</h2>
                <p>{html.escape(str(email))}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        ui.badges(
            [ui.BadgeItem("Tài khoản cá nhân", "secondary"), ui.BadgeItem("Bảo mật JWT", "outline")],
            key="profile_badges",
        )
        st.markdown('<p class="field-label" style="margin-top:14px">Ảnh đại diện</p>', unsafe_allow_html=True)
        st.caption(
            "JPEG, PNG hoặc WebP · tối đa 2 MB. "
            "Ảnh được thu nhỏ và lưu an toàn trong tài khoản."
        )
        uploaded_avatar = st.file_uploader(
            "Chọn ảnh mới",
            type=["jpg", "jpeg", "png", "webp"],
            key="profile_avatar_upload",
        )
        save_avatar_col, delete_avatar_col = st.columns(2)
        with save_avatar_col:
            if st.button(
                "Lưu ảnh đại diện",
                type="primary",
                disabled=uploaded_avatar is None,
                width="stretch",
            ):
                image_data = uploaded_avatar.getvalue()
                if len(image_data) > 2 * 1024 * 1024:
                    st.error("Ảnh đại diện không được lớn hơn 2 MB.")
                elif not uploaded_avatar.type:
                    st.error("Không xác định được định dạng ảnh.")
                else:
                    success, result = update_avatar_api(
                        image_data,
                        uploaded_avatar.name,
                        uploaded_avatar.type,
                    )
                    if success:
                        st.session_state["_avatar_user_id"] = user_id
                        st.session_state["_avatar_loaded"] = True
                        st.session_state["avatar_data"] = result
                        st.session_state["avatar_load_error"] = None
                        st.session_state[
                            "_clear_profile_avatar_upload"
                        ] = True
                        user = st.session_state.get("user")
                        if isinstance(user, dict):
                            user["has_avatar"] = True
                        queue_notification(
                            "success",
                            "Cập nhật ảnh đại diện thành công!",
                        )
                        st.rerun()
                    else:
                        st.error(get_api_error(result))
        with delete_avatar_col:
            if st.button(
                "Xóa ảnh",
                disabled=not bool(avatar_data),
                width="stretch",
            ):
                success, result = delete_avatar_api()
                if success:
                    st.session_state["_avatar_user_id"] = user_id
                    st.session_state["_avatar_loaded"] = True
                    st.session_state["avatar_data"] = None
                    st.session_state["avatar_load_error"] = None
                    user = st.session_state.get("user")
                    if isinstance(user, dict):
                        user["has_avatar"] = False
                    queue_notification(
                        "success",
                        "Đã xóa ảnh đại diện.",
                    )
                    st.rerun()
                else:
                    st.error(get_api_error(result))
    avatar_error = st.session_state.get("avatar_load_error")
    if avatar_error:
        st.warning(
            "Không thể tải ảnh đại diện: "
            f"{html.escape(str(avatar_error))}"
        )

    with settings_col, st.container(border=True, key="card-profile-settings"):
        active_profile_tab = ui.tabs(
            ["Thông tin tài khoản", "Bảo mật"],
            value="Thông tin tài khoản",
            key="profile_tabs",
        )
        if active_profile_tab == "Thông tin tài khoản":
            records_table(
                [
                    {"field": "Mã người dùng", "value": f"#{user_id}"},
                    {"field": "Tên đăng nhập", "value": str(username)},
                    {"field": "Email", "value": str(email) or "—"},
                    {"field": "Ảnh đại diện", "value": "Đã có" if avatar_data else "Chưa có"},
                ],
                [("field", "Thông tin", "left"), ("value", "Giá trị", "left")],
                key="profile_info_table",
            )
        _render_profile_tab(active_profile_tab, email)


def _render_profile_tab(active_profile_tab, email):
    """Nội dung tab bên phải: cập nhật email hoặc đổi mật khẩu."""
    if active_profile_tab == "Thông tin tài khoản":
        with st.container():
            st.markdown('<div class="section-head"><h3>Cập nhật email</h3>'
                        '<p>Thay đổi địa chỉ dùng cho tài khoản.</p></div>', unsafe_allow_html=True)
            with st.form("update_email_form"):
                st.text_input(
                    "Email hiện tại",
                    value=email,
                    disabled=True,
                )
                new_email = st.text_input(
                    "Email mới",
                    value=email,
                    placeholder="name@example.com",
                )

                if st.form_submit_button(
                    "Lưu thay đổi",
                    type="primary",
                    width="stretch",
                ):
                    new_email = new_email.strip().lower()

                    if not re.fullmatch(
                        r"[^@\s]+@[^@\s]+\.[^@\s]+",
                        new_email,
                    ):
                        st.error("Email không đúng định dạng.")
                    elif new_email == str(email).strip().lower():
                        st.info("Email mới trùng với email hiện tại.")
                    else:
                        success, result = update_profile_api(new_email)

                        if success:
                            st.session_state.user = result
                            show_notification(
                                "success",
                                "Cập nhật email thành công!",
                            )
                        else:
                            st.error(get_api_error(result))

    elif active_profile_tab == "Bảo mật":
        with st.container():
            st.markdown('<div class="section-head"><h3>Đổi mật khẩu</h3>'
                        '<p>Sau khi đổi, bạn cần đăng nhập lại.</p></div>', unsafe_allow_html=True)
            with st.form("change_password_form"):
                current_password = st.text_input(
                    "Mật khẩu hiện tại",
                    type="password",
                )
                new_password = st.text_input(
                    "Mật khẩu mới",
                    type="password",
                    help="Mật khẩu phải có từ 8 đến 128 ký tự.",
                )
                confirm_password = st.text_input(
                    "Nhập lại mật khẩu mới",
                    type="password",
                )

                if st.form_submit_button(
                    "Đổi mật khẩu",
                    type="primary",
                    width="stretch",
                ):
                    if not current_password:
                        st.error("Vui lòng nhập mật khẩu hiện tại.")
                    elif len(new_password) < 8 or len(new_password) > 128:
                        st.error(
                            "Mật khẩu mới phải có từ 8 đến 128 ký tự."
                        )
                    elif new_password != confirm_password:
                        st.error("Mật khẩu xác nhận không khớp.")
                    else:
                        success, result = change_password_api(
                            current_password,
                            new_password,
                        )

                        if success:
                            api_logout()
                            queue_notification(
                                "success",
                                (
                                    "Đổi mật khẩu thành công! "
                                    "Vui lòng đăng nhập lại."
                                ),
                            )
                            st.rerun()
                        else:
                            st.error(get_api_error(result))
