"""Reusable Streamlit Ant Design components."""

import html

import streamlit_antd_components as sac


def avatar_initials(name):
    """Return safe initials for the shared account avatar."""
    parts = str(name or "").strip().split()
    initials = "".join(part[0] for part in parts[:2]) or "?"
    return html.escape(initials.upper())


def show_empty_state(label, description, icon="InboxOutlined"):
    """Render a consistent Ant Design empty state."""
    sac.result(
        label=label,
        description=description,
        status="info",
        icon=sac.AntIcon(icon, color="#df527f"),
    )
