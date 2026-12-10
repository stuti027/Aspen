import base64
import hmac
import logging
import secrets
import time
from typing import Literal
from urllib.parse import urlencode, urlsplit, urlunsplit

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.schemas import (
    PasswordResetComplete,
    PasswordResetRequest,
    Token,
    UserCreate,
    UserLogin,
    UserProfile,
)
from app.auth.github import (
    GitHubOAuthError,
    exchange_code as exchange_github_code,
    get_github_identity,
)
from app.auth.google import (
    GoogleOAuthError,
    exchange_code as exchange_google_code,
    get_google_identity,
)
from app.auth.service import (
    ALGORITHM,
    InvalidPasswordResetTokenError,
    OAuthAccountConflictError,
    authenticate_user,
    create_access_token,
    create_password_reset_token,
    create_user,
    get_or_link_oauth_user,
    reset_user_password,
)
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.services.email_service import EmailDeliveryError, send_password_reset_email


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

GOOGLE_STATE_COOKIE = "google_oauth_state"
GITHUB_STATE_MAX_AGE_SECONDS = 600
logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


def _github_state_signature(payload: str) -> str:
    digest = hmac.new(
        settings.secret_key.encode("utf-8"),
        payload.encode("utf-8"),
        digestmod="sha256",
    ).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _create_github_state() -> str:
    payload = f"{int(time.time())}.{secrets.token_urlsafe(32)}"
    return f"{payload}.{_github_state_signature(payload)}"


def _is_valid_github_state(state: str | None) -> bool:
    if not state:
        return False
    try:
        timestamp, nonce, signature = state.split(".", 2)
        issued_at = int(timestamp)
    except (ValueError, TypeError):
        return False

    now = int(time.time())
    if (
        not nonce
        or issued_at > now + 60
        or now - issued_at > GITHUB_STATE_MAX_AGE_SECONDS
    ):
        return False

    payload = f"{timestamp}.{nonce}"
    return hmac.compare_digest(signature, _github_state_signature(payload))


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.secret_key,
            algorithms=[ALGORITHM],
        )
    except JWTError:
        raise unauthorized from None

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdecimal():
        raise unauthorized

    user = db.get(User, int(subject))
    if user is None:
        raise unauthorized
    return user


def _oauth_redirect(
    provider: Literal["github", "google"],
    *,
    error: str | None = None,
    token: str | None = None,
    email: str | None = None,
) -> RedirectResponse:
    frontend_url = settings.frontend_url.rstrip("/")
    if error is not None:
        error_key = "oauth_error" if provider == "github" else f"{provider}_error"
        redirect_url = (
            f"{frontend_url}/login?"
            f"{urlencode({error_key: error})}"
        )
    elif provider == "github":
        redirect_url = f"{frontend_url}/home?{urlencode({'token': token})}"
    else:
        redirect_url = (
            f"{frontend_url}/login#"
            f"{urlencode({'access_token': token, 'email': email})}"
        )

    response = RedirectResponse(redirect_url, status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(
        f"{provider}_oauth_state",
        path=f"/api/auth/{provider}/callback",
    )
    return response


@router.get("/github/login")
@router.get("/github")
def github_login(request: Request):
    if not settings.github_client_id or not settings.github_client_secret:
        return _oauth_redirect("github", error="not_configured")

    callback_uri = urlsplit(settings.github_redirect_uri)
    if callback_uri.scheme and callback_uri.netloc and (
        request.url.scheme.casefold() != callback_uri.scheme.casefold()
        or request.url.netloc.casefold() != callback_uri.netloc.casefold()
    ):
        canonical_login_url = urlunsplit(
            (
                callback_uri.scheme,
                callback_uri.netloc,
                f"{callback_uri.path.rsplit('/', 1)[0]}/login",
                "",
                "",
            )
        )
        return RedirectResponse(
            canonical_login_url,
            status_code=status.HTTP_302_FOUND,
        )

    state = _create_github_state()
    authorization_url = "https://github.com/login/oauth/authorize?" + urlencode(
        {
            "client_id": settings.github_client_id,
            "redirect_uri": settings.github_redirect_uri,
            "scope": "user:email",
            "state": state,
            "allow_signup": "true",
        }
    )
    response = RedirectResponse(authorization_url, status_code=status.HTTP_302_FOUND)
    return response


@router.get("/github/callback")
def github_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    if error:
        return _oauth_redirect("github", error="cancelled")
    if not _is_valid_github_state(state):
        logger.warning("GitHub OAuth callback rejected an invalid or expired state.")
        return _oauth_redirect("github", error="invalid_state")
    if not code:
        logger.warning("GitHub OAuth callback did not include an authorization code.")
        return _oauth_redirect("github", error="token_exchange_failed")

    try:
        access_token = exchange_github_code(code)
        identity = get_github_identity(access_token)
    except GitHubOAuthError as error:
        logger.exception("GitHub OAuth callback failed.")
        return _oauth_redirect("github", error=error.oauth_error)

    try:
        user = get_or_link_oauth_user(
            db,
            email=identity.email,
            github_id=identity.github_id,
            username=identity.username,
        )
        db.commit()
        db.refresh(user)
    except OAuthAccountConflictError:
        db.rollback()
        return _oauth_redirect("github", error="account_conflict")
    except SQLAlchemyError:
        db.rollback()
        logger.exception("GitHub OAuth callback could not save the user.")
        return _oauth_redirect("github", error="db_error")

    token = create_access_token({"sub": str(user.id)})
    return _oauth_redirect("github", token=token, email=user.email)


@router.get("/google")
def google_login():
    if not settings.google_client_id or not settings.google_client_secret:
        return _oauth_redirect("google", error="not_configured")

    state = secrets.token_urlsafe(32)
    authorization_url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    response = RedirectResponse(authorization_url, status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        GOOGLE_STATE_COOKIE,
        state,
        max_age=600,
        httponly=True,
        secure=settings.app_env.lower() == "production",
        samesite="lax",
        path="/api/auth/google/callback",
    )
    return response


@router.get("/google/callback")
def google_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    google_oauth_state: str | None = Cookie(default=None, alias=GOOGLE_STATE_COOKIE),
    db: Session = Depends(get_db),
):
    if error:
        return _oauth_redirect("google", error="cancelled")
    if (
        not state
        or not google_oauth_state
        or not hmac.compare_digest(state, google_oauth_state)
    ):
        return _oauth_redirect("google", error="state")
    if not code:
        return _oauth_redirect("google", error="failed")

    try:
        access_token = exchange_google_code(code)
        identity = get_google_identity(access_token)
    except GoogleOAuthError:
        return _oauth_redirect("google", error="failed")

    try:
        user = get_or_link_oauth_user(
            db,
            email=identity.email,
            google_id=identity.google_id,
        )
        db.commit()
        db.refresh(user)
    except OAuthAccountConflictError:
        db.rollback()
        return _oauth_redirect("google", error="account_conflict")
    except IntegrityError:
        db.rollback()
        return _oauth_redirect("google", error="account_conflict")

    token = create_access_token({"sub": str(user.id)})
    return _oauth_redirect("google", token=token, email=user.email)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    user_data: UserCreate,
    db: Session = Depends(get_db),
):
    user = create_user(db, user_data)

    return {
        "id": user.id,
        "email": user.email,
    }


@router.post("/login", response_model=Token)
def login(
    user_data: UserLogin,
    db: Session = Depends(get_db),
):
    user = authenticate_user(
        db,
        user_data.email,
        user_data.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    access_token = create_access_token(
        {"sub": str(user.id)}
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserProfile)
def get_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/forgot-password")
def forgot_password(
    request: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    user = db.scalar(
        select(User).where(func.lower(User.email) == request.email.lower())
    )
    if user is not None:
        token = create_password_reset_token(db, user)
        try:
            send_password_reset_email(user.email, token)
        except EmailDeliveryError:
            logger.exception("Could not deliver a password reset email.")

    return {
        "message": "If an account exists for that email, a password reset link is on its way."
    }


@router.post("/reset-password")
def reset_password(
    request: PasswordResetComplete,
    db: Session = Depends(get_db),
):
    try:
        reset_user_password(db, request.token, request.password)
    except InvalidPasswordResetTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This password reset link is invalid or expired. Request a new one.",
        ) from error

    return {"message": "Password reset successfully."}