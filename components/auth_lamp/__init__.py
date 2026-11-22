"""Static Custom Component cho màn đăng nhập Lamp."""

from pathlib import Path

import streamlit.components.v1 as components


COMPONENT_DIR = Path(__file__).resolve().parent
_auth_lamp = components.declare_component(
    "auth_lamp",
    path=str(COMPONENT_DIR),
)


def auth_lamp(lamp_on=False, key="auth_lamp"):
    """Render đèn bàn và trả về trạng thái bật/tắt do người dùng chọn."""
    if not isinstance(lamp_on, bool):
        raise ValueError("lamp_on phải là True hoặc False.")

    return _auth_lamp(
        lamp_on=lamp_on,
        key=key,
        default={"lamp_on": lamp_on},
    )
