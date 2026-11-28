import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from ui.helpers import load_data


class AnimatedUiTests(unittest.TestCase):
    def test_initial_data_load_shows_skeleton_once_per_user(self):
        session_state = {
            "access_token": "test-token",
            "user": {"id": 42},
        }
        placeholder = MagicMock()
        streamlit_stub = SimpleNamespace(
            session_state=session_state,
            empty=MagicMock(return_value=placeholder),
            error=MagicMock(),
        )

        with patch("ui.helpers.st", streamlit_stub), patch(
            "ui.helpers.get_transactions_api",
            return_value=[],
        ), patch("ui.helpers.get_categories_api", return_value=[]):
            load_data()
            load_data()

        streamlit_stub.empty.assert_called_once_with()
        placeholder.markdown.assert_called_once()
        placeholder.empty.assert_called_once_with()
        self.assertIn(
            "skeleton-shimmer",
            placeholder.markdown.call_args.args[0],
        )

    def test_notifications_use_short_lived_streamlit_toasts(self):
        app = AppTest.from_string(
            "from ui.notifications import _render_notification\n"
            "_render_notification('success', 'Saved')"
        )
        with patch("ui.notifications.st.toast") as toast:
            app.run()

        self.assertEqual(app.exception, [])
        toast.assert_called_once_with(
            "Saved",
            icon="✅",
            duration="short",
        )


if __name__ == "__main__":
    unittest.main()
