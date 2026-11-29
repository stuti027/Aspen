import json
from dataclasses import dataclass
from json import JSONDecodeError
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.core.config import settings


class GoogleOAuthError(Exception):
    pass


@dataclass(frozen=True)
class GoogleIdentity:
    google_id: str
    email: str


def _read_json(request: Request) -> object:
    try:
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read())
    except (URLError, TimeoutError, JSONDecodeError) as error:
        raise GoogleOAuthError("Google authentication request failed.") from error


def exchange_code(code: str) -> str:
    request = Request(
        "https://oauth2.googleapis.com/token",
        data=urlencode(
            {
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": settings.google_redirect_uri,
            }
        ).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    payload = _read_json(request)
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("access_token"), str)
        or not payload["access_token"]
    ):
        raise GoogleOAuthError("Google did not return an access token.")
    return payload["access_token"]


def get_google_identity(access_token: str) -> GoogleIdentity:
    request = Request(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {access_token}",
        },
    )
    profile = _read_json(request)
    if (
        not isinstance(profile, dict)
        or not isinstance(profile.get("sub"), str)
        or not profile["sub"]
        or not isinstance(profile.get("email"), str)
        or profile.get("email_verified") is not True
    ):
        raise GoogleOAuthError("Google did not return a verified user identity.")

    return GoogleIdentity(
        google_id=profile["sub"],
        email=profile["email"].strip().lower(),
    )
