import unittest
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

import ui.views.auth as auth_view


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

    def test_login_mode_initializes_sliding_component(self):
        app = self._run_app("login")
        self.assertEqual([entry.message for entry in app.exception], [])
        self.assertEqual(app.session_state.auth_mode, "login")

    def test_register_mode_initializes_sliding_component(self):
        app = self._run_app("register")
        self.assertEqual([entry.message for entry in app.exception], [])
        self.assertEqual(app.session_state.auth_mode, "register")

    def test_invalid_auth_mode_falls_back_to_login(self):
        app = self._run_app("invalid")
        self.assertEqual(app.session_state.auth_mode, "login")

    def test_register_rejects_mismatched_passwords_without_api_call(self):
        with (
            patch.object(auth_view, "api_register") as api_register,
            patch.object(auth_view.st, "rerun"),
        ):
            app = self._run_app("register")
            auth_view._handle_register_payload({
                "username": "tester",
                "email": "tester@example.com",
                "password": "12345678",
                "confirm_password": "87654321",
            })

        api_register.assert_not_called()

    def test_register_calls_api_with_real_payload(self):
        with (
            patch.object(auth_view, "api_register", return_value=(True, {})) as api_register,
            patch.object(auth_view.st, "rerun"),
        ):
            auth_view._handle_register_payload({
                "username": "tester",
                "email": "tester@example.com",
                "password": "12345678",
                "confirm_password": "12345678",
            })
        api_register.assert_called_once_with(
            "tester",
            "tester@example.com",
            "12345678",
        )

    def test_successful_login_calls_api_and_loads_user(self):
        with (
            patch.object(auth_view, "api_logout"),
            patch.object(auth_view, "api_login", return_value=(True, "OK")),
            patch.object(auth_view.st, "rerun"),
            patch.object(auth_view, "get_current_user", return_value={
                "id": 101,
                "username": "tester",
                "has_avatar": False,
            }),
        ):
            auth_view._handle_login_payload({
                "identifier": "tester@example.com",
                "password": "12345678",
            })

        self.assertTrue(st.session_state.logged_in)
        self.assertEqual(st.session_state.active_page, "Tổng quan")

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


if __name__ == "__main__":
    unittest.main()
