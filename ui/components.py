"""Reusable Streamlit Ant Design components."""

import base64
import html

import streamlit as st
import streamlit_antd_components as sac

from api_client import get_avatar_api


def avatar_initials(name):
    """Return safe initials for the shared account avatar."""
    parts = str(name or "").strip().split()
    initials = "".join(part[0] for part in parts[:2]) or "?"
    return html.escape(initials.upper())


def avatar_content(name, image_data=None):
    """Render a saved avatar image or fall back to account initials."""
    if image_data:
        encoded_image = base64.b64encode(image_data).decode("ascii")
        return (
            '<img src="data:image/webp;base64,'
            f'{encoded_image}" alt="Ảnh đại diện">'
        )

    return avatar_initials(name)


def current_avatar_data(user_id, has_avatar):
    """Load each user's avatar at most once per Streamlit session."""
    if user_id is None:
        return None

    if st.session_state.get("_avatar_user_id") != user_id:
        st.session_state["_avatar_user_id"] = user_id
        st.session_state["_avatar_loaded"] = False
        st.session_state["avatar_data"] = None
        st.session_state["avatar_load_error"] = None

    if not has_avatar:
        st.session_state["_avatar_loaded"] = True
        return st.session_state.get("avatar_data")

    if not st.session_state.get("_avatar_loaded"):
        success, result = get_avatar_api()
        st.session_state["_avatar_loaded"] = True
        if success:
            st.session_state["avatar_data"] = result
            st.session_state["avatar_load_error"] = None
        else:
            st.session_state["avatar_data"] = None
            st.session_state["avatar_load_error"] = result

    return st.session_state.get("avatar_data")


def show_empty_state(label, description, icon="InboxOutlined"):
    """Render a consistent Ant Design empty state."""
    sac.result(
        label=label,
        description=description,
        status="info",
        icon=sac.AntIcon(icon, color="#0e5c4f"),
    )
