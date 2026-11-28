import unittest
from pathlib import Path
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

import ui.helpers as helpers
import ui.layout as layout_view
import ui.views.dashboard as dashboard_view
import ui.views.auth as auth_view


LOGIN_FIELDS = ["Email", "Mật khẩu"]
REGISTER_FIELDS = ["Tên đăng nhập", "Email", "Mật khẩu", "Nhập lại mật khẩu"]


class AuthViewTests(unittest.TestCase):
    def _run_app(self, auth_mode="login"):
        app = AppTest.from_string(
            (
                "import streamlit as st\n"
                f"st.session_state.setdefault('auth_mode', '{auth_mode}')\n"
                "from ui.views.auth import show_auth_page\n"
                "show_auth_page()"
            ),
            default_timeout=20,
        )
        app.run()
        return app

    def test_login_mode_renders_login_form(self):
        app = self._run_app("login")

        self.assertEqual([entry.message for entry in app.exception], [])
        self.assertEqual([field.label for field in app.text_input], LOGIN_FIELDS)

    def test_register_mode_renders_register_form(self):
        app = self._run_app("register")

        self.assertEqual([entry.message for entry in app.exception], [])
        self.assertEqual([field.label for field in app.text_input], REGISTER_FIELDS)

    def test_invalid_auth_mode_falls_back_to_login(self):
        app = self._run_app("invalid")

        self.assertEqual(app.session_state.auth_mode, "login")
        self.assertEqual([field.label for field in app.text_input], LOGIN_FIELDS)

    def test_switches_between_login_and_register_below_the_form(self):
        app = self._run_app("login")
        next(button for button in app.button if button.label == "Đăng ký ngay").click().run()

        self.assertEqual(app.session_state.auth_mode, "register")
        self.assertEqual([field.label for field in app.text_input], REGISTER_FIELDS)

        next(button for button in app.button if button.label == "Đăng nhập ngay").click().run()

        self.assertEqual(app.session_state.auth_mode, "login")
        self.assertEqual([field.label for field in app.text_input], LOGIN_FIELDS)

    def test_register_rejects_mismatched_passwords_without_api_call(self):
        with patch.object(auth_view, "api_register") as api_register:
            app = self._run_app("register")
            app.text_input[0].set_value("tester")
            app.text_input[1].set_value("tester@example.com")
            app.text_input[2].set_value("12345678")
            app.text_input[3].set_value("87654321")
            app.button[0].click().run()

        api_register.assert_not_called()
        self.assertIn("Mật khẩu nhập lại không khớp.", [item.value for item in app.error])

    def test_session_state_rejects_invalid_auth_values(self):
        app = AppTest.from_string(
            (
                "import streamlit as st\n"
                "from ui.session import init_session\n"
                "st.session_state.auth_mode = 'invalid'\n"
                "init_session()\n"
            ),
            default_timeout=20,
        ).run()

        self.assertEqual([entry.message for entry in app.exception], [])
        self.assertEqual(app.session_state.auth_mode, "login")

    def test_successful_login_renders_dashboard_then_logout(self):
        def fake_login(username, password):
            st.session_state["access_token"] = "test-token"
            return True, "Đăng nhập thành công."

        with (
            patch.object(auth_view, "api_logout", return_value=None),
            patch.object(layout_view, "api_logout", return_value=None),
            patch.object(auth_view, "api_login", side_effect=fake_login),
            patch.object(
                auth_view,
                "get_current_user",
                return_value={"id": 101, "username": "Test", "has_avatar": False},
            ),
            patch.object(helpers, "get_transactions_api", return_value=[]),
            patch.object(helpers, "get_categories_api", return_value=[]),
            patch.object(dashboard_view, "get_budgets_api", return_value=(True, [])),
        ):
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "main.py"),
                default_timeout=20,
            )
            app.session_state["auth_session_initialized"] = True
            app.session_state["auth_mode"] = "login"
            app.session_state["sidebar_menu"] = "Dashboard"
            app.run()
            app.text_input[0].set_value("test-user")
            app.text_input[1].set_value("test-password")
            app.button[0].click().run()

            self.assertEqual([entry.message for entry in app.exception], [])
            self.assertTrue(app.session_state.logged_in)
            self.assertEqual(app.session_state.active_page, "Tổng quan")
            self.assertTrue(any("dashboard-banner" in item.value for item in app.markdown))

            next(button for button in app.button if button.label == "Đăng xuất").click().run()

        self.assertFalse(app.session_state.logged_in)
        self.assertEqual([field.label for field in app.text_input], LOGIN_FIELDS)


if __name__ == "__main__":
    unittest.main()
