import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.api.routes.auth import (
    _create_github_state,
    _is_valid_github_state,
    _oauth_redirect,
    github_callback,
    github_login,
)
from app.auth.github import (
    GitHubIdentity,
    GitHubOAuthError,
    exchange_code,
    get_github_identity,
)
from app.auth.service import ALGORITHM, get_or_link_oauth_user
from app.core.config import settings
from app.core.database import Base
from app.models.user import User


class GitHubIdentityTests(unittest.TestCase):
    def test_prefers_primary_verified_email_and_reads_username(self):
        profile = {"id": 123, "login": "octocat", "email": None}
        emails = [
            {"email": "other@example.com", "verified": True, "primary": False},
            {"email": "primary@example.com", "verified": True, "primary": True},
            {"email": "unverified@example.com", "verified": False, "primary": True},
        ]
        with patch("app.auth.github._read_json", side_effect=[profile, emails]):
            identity = get_github_identity("access-token")

        self.assertEqual(identity.github_id, 123)
        self.assertEqual(identity.email, "primary@example.com")
        self.assertEqual(identity.username, "octocat")

    def test_does_not_fetch_email_list_when_profile_email_is_available(self):
        profile = {"id": 123, "login": "octocat", "email": "public@example.com"}
        with patch("app.auth.github._read_json", return_value=profile) as read_json:
            identity = get_github_identity("access-token")

        self.assertEqual(identity.email, "public@example.com")
        self.assertEqual(read_json.call_count, 1)

    def test_uses_github_noreply_address_when_no_primary_verified_email_exists(self):
        profile = {"id": 123, "login": "octocat", "email": None}
        emails = [
            {"email": "other@example.com", "verified": True, "primary": False},
            {"email": "unverified@example.com", "verified": False, "primary": True},
        ]
        with patch("app.auth.github._read_json", side_effect=[profile, emails]):
            identity = get_github_identity("access-token")

        self.assertEqual(identity.email, "123+octocat@users.noreply.github.com")

    def test_reports_no_email_when_github_has_no_primary_email_or_username(self):
        profile = {"id": 123, "login": None, "email": None}
        with patch("app.auth.github._read_json", side_effect=[profile, []]):
            with self.assertRaises(GitHubOAuthError) as caught:
                get_github_identity("access-token")

        self.assertEqual(caught.exception.oauth_error, "no_email")

    def test_exchange_uses_json_and_rejects_github_error_payload(self):
        with (
            patch("app.auth.github.settings.github_client_id", "client-id"),
            patch("app.auth.github.settings.github_client_secret", "client-secret"),
            patch(
                "app.auth.github.settings.github_redirect_uri",
                "http://localhost/callback",
            ),
            patch(
                "app.auth.github._read_json",
                return_value={"error": "bad_verification_code"},
            ) as read_json,
        ):
            with self.assertRaisesRegex(GitHubOAuthError, "GitHub rejected") as caught:
                exchange_code("oauth-code")

        self.assertEqual(caught.exception.oauth_error, "token_exchange_failed")
        request = read_json.call_args.args[0]
        self.assertEqual(request.get_header("Accept"), "application/json")
        self.assertEqual(
            request.data.decode(),
            "client_id=client-id&client_secret=client-secret&code=oauth-code&"
            "redirect_uri=http%3A%2F%2Flocalhost%2Fcallback",
        )


class OAuthUserTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)

    def tearDown(self):
        self.engine.dispose()

    def test_creates_passwordless_user_with_github_identity(self):
        with Session(self.engine) as db:
            user = get_or_link_oauth_user(
                db,
                email="  OctoCat@Example.com ",
                github_id=123,
                username="octocat",
            )
            db.commit()

            self.assertEqual(user.email, "octocat@example.com")
            self.assertEqual(user.username, "octocat")
            self.assertIsNone(user.password_hash)
            self.assertEqual(user.github_id, 123)

    def test_links_existing_account_without_replacing_password_or_username(self):
        with Session(self.engine) as db:
            user = User(
                email="octocat@example.com",
                username="existing-name",
                password_hash="existing-hash",
            )
            db.add(user)
            db.commit()

            linked_user = get_or_link_oauth_user(
                db,
                email=user.email,
                github_id=123,
                username="octocat",
            )

            self.assertEqual(linked_user.id, user.id)
            self.assertEqual(linked_user.username, "existing-name")
            self.assertEqual(linked_user.password_hash, "existing-hash")
            self.assertEqual(linked_user.github_id, 123)


class GitHubRedirectTests(unittest.TestCase):
    def test_github_state_is_signed_expiring_and_does_not_require_a_cookie(self):
        with patch("app.api.routes.auth.time.time", return_value=1000):
            state = _create_github_state()
            self.assertTrue(_is_valid_github_state(state))
            self.assertFalse(_is_valid_github_state(f"{state}tampered"))
            with patch("app.api.routes.auth.time.time", return_value=1601):
                self.assertFalse(_is_valid_github_state(state))
        self.assertFalse(_is_valid_github_state(None))

    def test_login_redirect_uses_callback_host_for_oauth(self):
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "server": ("localhost", 8000),
            "client": ("127.0.0.1", 50000),
            "root_path": "",
            "path": "/api/auth/github/login",
            "raw_path": b"/api/auth/github/login",
            "query_string": b"",
            "headers": [],
        }
        with (
            patch("app.api.routes.auth.settings.github_client_id", "client-id"),
            patch("app.api.routes.auth.settings.github_client_secret", "client-secret"),
            patch(
                "app.api.routes.auth.settings.github_redirect_uri",
                "http://127.0.0.1:8000/api/auth/github/callback",
            ),
        ):
            response = github_login(Request(scope))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.headers["location"],
            "http://127.0.0.1:8000/api/auth/github/login",
        )
        self.assertNotIn("set-cookie", response.headers)

    def test_github_errors_use_frontend_oauth_error_parameter(self):
        with patch(
            "app.api.routes.auth.settings.frontend_url",
            "http://localhost:5173",
        ):
            response = _oauth_redirect("github", error="account_conflict")

        self.assertEqual(response.status_code, 303)
        self.assertEqual(
            response.headers["location"],
            "http://localhost:5173/login?oauth_error=account_conflict",
        )

    def test_callback_creates_account_and_redirects_with_standard_access_token(self):
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as db:
                identity = GitHubIdentity(
                    github_id=123,
                    email="octocat@example.com",
                    username="octocat",
                )
                with (
                    patch(
                        "app.api.routes.auth.exchange_github_code",
                        return_value="github-access-token",
                    ),
                    patch(
                        "app.api.routes.auth.get_github_identity",
                        return_value=identity,
                    ),
                    patch(
                        "app.api.routes.auth.settings.frontend_url",
                        "http://localhost:5173",
                    ),
                ):
                    response = github_callback(
                        code="oauth-code",
                        state=_create_github_state(),
                        db=db,
                    )

                destination = urlsplit(response.headers["location"])
                token = parse_qs(destination.query)["token"][0]
                payload = jwt.decode(
                    token,
                    settings.secret_key,
                    algorithms=[ALGORITHM],
                )
                user = db.query(User).filter_by(github_id=123).one()

                self.assertEqual(response.status_code, 303)
                self.assertEqual(destination.path, "/home")
                self.assertEqual(payload["sub"], str(user.id))
                self.assertEqual(user.username, "octocat")
                self.assertIsNone(user.password_hash)
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
