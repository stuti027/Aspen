import json
from dataclasses import dataclass
from json import JSONDecodeError
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.core.config import settings


class GitHubOAuthError(Exception):
    def __init__(
        self,
        message: str,
        *,
        oauth_error: str = "github_api_failed",
    ):
        super().__init__(message)
        self.oauth_error = oauth_error


@dataclass(frozen=True)
class GitHubIdentity:
    github_id: int
    email: str
    username: str | None


def _read_json(request: Request) -> object:
    try:
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read())
    except (URLError, TimeoutError, JSONDecodeError) as error:
        raise GitHubOAuthError("GitHub authentication request failed.") from error


def exchange_code(code: str) -> str:
    request = Request(
        "https://github.com/login/oauth/access_token",
        data=urlencode(
            {
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret,
                "code": code,
                "redirect_uri": settings.github_redirect_uri,
            }
        ).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Aspen",
        },
        method="POST",
    )
    try:
        payload = _read_json(request)
    except GitHubOAuthError as error:
        raise GitHubOAuthError(
            "GitHub token exchange request failed.",
            oauth_error="token_exchange_failed",
        ) from error
    if isinstance(payload, dict) and payload.get("error"):
        raise GitHubOAuthError(
            "GitHub rejected the OAuth code exchange.",
            oauth_error="token_exchange_failed",
        )
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("access_token"), str)
        or not payload["access_token"]
    ):
        raise GitHubOAuthError(
            "GitHub did not return an access token.",
            oauth_error="token_exchange_failed",
        )
    return payload["access_token"]


def get_github_identity(access_token: str) -> GitHubIdentity:
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {access_token}",
        "User-Agent": "Aspen",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    profile = _read_json(Request("https://api.github.com/user", headers=headers))
    if (
        not isinstance(profile, dict)
        or not isinstance(profile.get("id"), int)
        or isinstance(profile.get("id"), bool)
    ):
        raise GitHubOAuthError("GitHub returned an invalid user profile.")

    profile_email = profile.get("email")
    email = (
        profile_email.strip()
        if isinstance(profile_email, str) and profile_email.strip()
        else None
    )
    username = profile.get("login")

    if email is None:
        email_payload = _read_json(
            Request("https://api.github.com/user/emails", headers=headers)
        )
        if not isinstance(email_payload, list):
            raise GitHubOAuthError("GitHub did not return email information.")

        email = next(
            (
                item["email"].strip()
                for item in email_payload
                if isinstance(item, dict)
                and item.get("verified") is True
                and item.get("primary") is True
                and isinstance(item.get("email"), str)
                and item["email"].strip()
            ),
            None,
        )
        if email is None and isinstance(username, str) and username.strip():
            email = f'{profile["id"]}+{username.strip()}@users.noreply.github.com'
        if email is None:
            raise GitHubOAuthError(
                "GitHub did not provide a primary verified email or username.",
                oauth_error="no_email",
            )

    return GitHubIdentity(
        github_id=profile["id"],
        email=email.strip().lower(),
        username=(
            username.strip()
            if isinstance(username, str) and username.strip()
            else None
        ),
    )
