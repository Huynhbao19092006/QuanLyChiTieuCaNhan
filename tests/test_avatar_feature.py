import asyncio
import unittest
from io import BytesIO
from unittest.mock import patch

from fastapi import HTTPException
from PIL import Image
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel
from starlette.datastructures import Headers, UploadFile
from streamlit.testing.v1 import AppTest

import api
from database import _ensure_user_avatar_column
from models import User
import ui.components as ui_components
import ui.views.profile as profile_view


class AvatarFeatureTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SQLModel.metadata.create_all(self.engine)
        with Session(self.engine) as session:
            user = User(
                username="avatar-test",
                email="avatar-test@example.com",
                password_hash="not-used-by-this-test",
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            self.user_id = user.id

        self.session = Session(self.engine)
        self.user = self.session.get(User, self.user_id)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_avatar_upload_read_delete_and_profile_flag(self):
        source = BytesIO()
        Image.new("RGB", (800, 400), color=(40, 90, 160)).save(
            source,
            format="PNG",
        )

        upload = UploadFile(
            filename="profile.png",
            file=BytesIO(source.getvalue()),
            headers=Headers({"content-type": "image/png"}),
        )
        upload_response = asyncio.run(
            api.update_my_avatar(
                upload,
                self.user,
                self.session,
            )
        )
        self.assertEqual(upload_response.media_type, "image/webp")

        saved_image = Image.open(BytesIO(upload_response.body))
        self.assertEqual(saved_image.format, "WEBP")
        self.assertLessEqual(saved_image.width, 512)
        self.assertLessEqual(saved_image.height, 512)

        profile_response = api.read_users_me(self.user)
        self.assertTrue(profile_response["has_avatar"])

        avatar_response = api.read_my_avatar(self.user)
        self.assertEqual(avatar_response.status_code, 200)
        self.assertEqual(avatar_response.body, upload_response.body)

        delete_response = api.delete_my_avatar(
            self.user,
            self.session,
        )
        self.assertEqual(delete_response.status_code, 204)
        with self.assertRaises(HTTPException) as error:
            api.read_my_avatar(self.user)
        self.assertEqual(error.exception.status_code, 404)
        self.assertFalse(
            api.read_users_me(self.user)["has_avatar"]
        )

    def test_upload_rejects_non_image_content(self):
        upload = UploadFile(
            filename="not-an-image.png",
            file=BytesIO(b"not an image"),
            headers=Headers({"content-type": "image/png"}),
        )
        with self.assertRaises(HTTPException) as error:
            asyncio.run(
                api.update_my_avatar(
                    upload,
                    self.user,
                    self.session,
                )
            )
        self.assertEqual(error.exception.status_code, 400)
        self.assertIsNone(self.user.avatar_data)

    def test_upload_enforces_size_and_image_mime_type(self):
        oversized_upload = UploadFile(
            filename="large.png",
            file=BytesIO(b"x" * (api.AVATAR_MAX_BYTES + 1)),
            headers=Headers({"content-type": "image/png"}),
        )
        with self.assertRaises(HTTPException) as size_error:
            asyncio.run(
                api.update_my_avatar(
                    oversized_upload,
                    self.user,
                    self.session,
                )
            )
        self.assertEqual(size_error.exception.status_code, 413)

        unsupported_upload = UploadFile(
            filename="avatar.txt",
            file=BytesIO(b"not an image"),
            headers=Headers({"content-type": "text/plain"}),
        )
        with self.assertRaises(HTTPException) as type_error:
            asyncio.run(
                api.update_my_avatar(
                    unsupported_upload,
                    self.user,
                    self.session,
                )
            )
        self.assertEqual(type_error.exception.status_code, 415)

    def test_avatar_endpoints_are_registered_for_multipart_upload(self):
        schema = api.app.openapi()
        avatar_routes = schema["paths"]["/users/me/avatar"]
        self.assertTrue({"get", "put", "delete"}.issubset(avatar_routes))
        self.assertIn(
            "multipart/form-data",
            avatar_routes["put"]["requestBody"]["content"],
        )
        self.assertIn(
            "has_avatar",
            schema["components"]["schemas"]["UserRead"]["properties"],
        )

    def test_profile_renders_avatar_controls_with_initials_fallback(self):
        app = AppTest.from_string(
            "import streamlit as st\n"
            "st.session_state.user = {'id': 42, 'username': 'Bao', "
            "'email': 'bao@example.com', 'has_avatar': False}\n"
            "from ui.views.profile import show_profile\n"
            "show_profile()"
        )
        with patch.object(
            profile_view.ui,
            "tabs",
            return_value="Thông tin tài khoản",
        ):
            app.run()

        self.assertEqual(
            [entry.message for entry in app.exception],
            [],
        )
        self.assertIn("Chọn ảnh mới", [item.label for item in app.file_uploader])

    def test_avatar_is_fetched_once_per_user_session(self):
        app = AppTest.from_string(
            "from ui.components import current_avatar_data\n"
            "current_avatar_data(42, True)\n"
            "current_avatar_data(42, True)"
        )
        with patch.object(
            ui_components,
            "get_avatar_api",
            return_value=(True, b"normalized-webp"),
        ) as get_avatar:
            app.run()
            app.run()

        self.assertEqual(
            [entry.message for entry in app.exception],
            [],
        )
        get_avatar.assert_called_once_with()

    def test_avatar_database_migration_is_idempotent(self):
        old_engine = create_engine("sqlite://")
        with old_engine.begin() as connection:
            connection.execute(text(
                'CREATE TABLE "user" (id INTEGER PRIMARY KEY)'
            ))

        _ensure_user_avatar_column(old_engine)
        _ensure_user_avatar_column(old_engine)

        column_names = {
            column["name"]
            for column in inspect(old_engine).get_columns("user")
        }
        self.assertIn("avatar_data", column_names)
        old_engine.dispose()


if __name__ == "__main__":
    unittest.main()
