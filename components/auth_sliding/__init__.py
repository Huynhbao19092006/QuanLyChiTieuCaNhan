"""Sliding Sign In / Sign Up custom component."""

from pathlib import Path

import streamlit.components.v1 as components


COMPONENT_DIR = Path(__file__).resolve().parent
_auth_sliding = components.declare_component(
    "auth_sliding",
    path=str(COMPONENT_DIR),
)


def auth_sliding(mode="login", error="", key="auth_sliding"):
    return _auth_sliding(
        mode=mode,
        error=error,
        key=key,
        default={"action": "", "nonce": ""},
    )
