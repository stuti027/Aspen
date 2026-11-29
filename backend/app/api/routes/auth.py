import hmac
import logging
import secrets
from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Cookie, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.email import EmailDeliveryError, send_password_reset_email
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


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

GITHUB_STATE_COOKIE = "github_oauth_state"
GOOGLE_STATE_COOKIE = "google_oauth_state"
logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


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
    frontend_url = f"{settings.frontend_base_url.rstrip('/')}/login"
    if error is not None:
        redirect_url = f"{frontend_url}?{urlencode({f'{provider}_error': error})}"
    else:
        redirect_url = f"{frontend_url}#{urlencode({'access_token': token, 'email': email})}"

    response = RedirectResponse(redirect_url, status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(
        f"{provider}_oauth_state",
        path=f"/api/auth/{provider}/callback",
    )
    return response


@router.get("/github")
def github_login():
    if not settings.github_client_id or not settings.github_client_secret:
        return _oauth_redirect("github", error="not_configured")

    state = secrets.token_urlsafe(32)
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
    response.set_cookie(
        GITHUB_STATE_COOKIE,
        state,
        max_age=600,
        httponly=True,
        secure=settings.app_env.lower() == "production",
        samesite="lax",
        path="/api/auth/github/callback",
    )
    return response


@router.get("/github/callback")
def github_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    github_oauth_state: str | None = Cookie(default=None, alias=GITHUB_STATE_COOKIE),
    db: Session = Depends(get_db),
):
    if error:
        return _oauth_redirect("github", error="cancelled")
    if (
        not state
        or not github_oauth_state
        or not hmac.compare_digest(state, github_oauth_state)
    ):
        return _oauth_redirect("github", error="state")
    if not code:
        return _oauth_redirect("github", error="failed")

    try:
        access_token = exchange_github_code(code)
        identity = get_github_identity(access_token)
    except GitHubOAuthError:
        return _oauth_redirect("github", error="failed")

    try:
        user = get_or_link_oauth_user(
            db,
            email=identity.email,
            github_id=identity.github_id,
        )
        db.commit()
        db.refresh(user)
    except OAuthAccountConflictError:
        db.rollback()
        return _oauth_redirect("github", error="account_conflict")
    except IntegrityError:
        db.rollback()
        return _oauth_redirect("github", error="account_conflict")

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


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    request: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    if not settings.smtp_host or not settings.smtp_from_email:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset email is not configured. Contact the administrator.",
        )

    user = db.scalar(
        select(User).where(func.lower(User.email) == request.email.lower())
    )
    if user is not None:
        token = create_password_reset_token(db, user)
        try:
            send_password_reset_email(user.email, token)
        except EmailDeliveryError:
            user.password_reset_token_hash = None
            user.password_reset_expires_at = None
            db.commit()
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