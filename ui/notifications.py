"""Thông báo hiển thị ngay hoặc giữ qua lần rerun."""

import streamlit as st
import streamlit_antd_components as sac


def _render_notification(kind, message):
    colors = {
        "success": "success",
        "error": "error",
        "warning": "warning",
        "info": "info",
    }
    sac.alert(
        label=message,
        color=colors.get(kind, "info"),
        icon=True,
        variant="light",
        radius="md",
    )


def queue_notification(kind, message):
    """Lưu thông báo để hiển thị đúng một lần sau lần rerun kế tiếp."""
    notifications = st.session_state.setdefault(
        "flash_notifications",
        [],
    )
    notifications.append({
        "kind": kind,
        "message": message,
    })


def show_notification(kind, message, persist=False):
    """Hiển thị ngay hoặc giữ thông báo qua lần rerun."""
    if persist:
        queue_notification(kind, message)
    else:
        _render_notification(kind, message)


def flush_notifications():
    """Hiển thị rồi xóa các thông báo đã chờ."""
    notifications = st.session_state.pop(
        "flash_notifications",
        [],
    )
    for notification in notifications:
        _render_notification(
            notification["kind"],
            notification["message"],
        )
