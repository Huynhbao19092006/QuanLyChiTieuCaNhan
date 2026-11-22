import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import ui.views.auth as auth_view


class AuthViewLampTests(unittest.TestCase):
    def _run_app(self, lamp_on=False, auth_mode="login"):
        app = AppTest.from_string(
            (
                "import streamlit as st\n"
                "st.session_state.auth_lamp_on = "
                f"{'True' if lamp_on else 'False'}\n"
                "st.session_state.auth_mode = "
                f"'{auth_mode}'\n"
                "from ui.views.auth import show_auth_page\n"
                "show_auth_page()"
            ),
            default_timeout=20,
        )
        with patch.object(
            auth_view,
            "auth_lamp",
            return_value=None,
        ):
            app.run()
        return app

    def test_night_mode_hides_login_form(self):
        app = self._run_app(False, "login")

        self.assertEqual(
            [entry.message for entry in app.exception],
            [],
        )
        self.assertEqual(app.text_input, [])

    def test_day_mode_renders_login_form(self):
        app = self._run_app(True, "login")

        self.assertEqual(
            [entry.message for entry in app.exception],
            [],
        )
        self.assertEqual(
            [field.label for field in app.text_input],
            ["Tên đăng nhập", "Mật khẩu"],
        )
        self.assertIn(
            "auth_switch_register",
            [button.key for button in app.button],
        )

    def test_day_register_mode_renders_register_form(self):
        app = self._run_app(True, "register")

        self.assertEqual(
            [entry.message for entry in app.exception],
            [],
        )
        self.assertEqual(
            [field.label for field in app.text_input],
            [
                "Tên đăng nhập",
                "Email",
                "Mật khẩu",
                "Xác nhận mật khẩu",
            ],
        )
        self.assertIn(
            "auth_switch_login",
            [button.key for button in app.button],
        )

    def test_session_state_rejects_invalid_auth_values(self):
        app = AppTest.from_string(
            (
                "import streamlit as st\n"
                "from ui.session import init_session\n"
                "st.session_state.auth_lamp_on = 'invalid'\n"
                "st.session_state.auth_mode = 'invalid'\n"
                "init_session()\n"
                "st.write(st.session_state.auth_lamp_on)\n"
                "st.write(st.session_state.auth_mode)\n"
            ),
            default_timeout=20,
        ).run()

        self.assertEqual(
            [entry.message for entry in app.exception],
            [],
        )
        self.assertEqual(app.session_state.auth_lamp_on, False)
        self.assertEqual(app.session_state.auth_mode, "login")


if __name__ == "__main__":
    unittest.main()
