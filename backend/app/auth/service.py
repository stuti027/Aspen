import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.auth.schemas import UserCreate
from app.core.config import settings
from app.models.user import User


pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
)

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60


class OAuthAccountConflictError(Exception):
    pass


class InvalidPasswordResetTokenError(Exception):
    pass


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    return pwd_context.verify(
        plain_password,
        hashed_password,
    )


def create_access_token(data: dict) -> str:
    to_encode = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update({"exp": expire})

    return jwt.encode(
        to_encode,
        settings.secret_key,
        algorithm=ALGORITHM,
    )


def create_user(
    db: Session,
    user_data: UserCreate,
) -> User:
    password_hash = hash_password(user_data.password)

    user = User(
        email=user_data.email,
        username=user_data.username,
        password_hash=password_hash,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


def get_or_link_oauth_user(
    db: Session,
    *,
    email: str,
    github_id: int | None = None,
    google_id: str | None = None,
    username: str | None = None,
) -> User:
    if (github_id is None) == (google_id is None):
        raise ValueError("Provide exactly one OAuth provider ID.")

    email = email.strip().lower()
    provider_column = User.github_id if github_id is not None else User.google_id
    provider_id = github_id if github_id is not None else google_id
    user_by_provider = db.scalar(
        select(User).where(provider_column == provider_id)
    )
    user_by_email = db.scalar(
        select(User).where(func.lower(User.email) == email)
    )

    if user_by_provider is not None:
        if user_by_email is not None and user_by_email.id != user_by_provider.id:
            raise OAuthAccountConflictError
        user = user_by_provider
        user.email = email
        if not user.username and username:
            user.username = username
        return user

    if user_by_email is not None:
        if github_id is not None:
            if user_by_email.github_id is not None:
                raise OAuthAccountConflictError
            user_by_email.github_id = github_id
        else:
            if user_by_email.google_id is not None:
                raise OAuthAccountConflictError
            user_by_email.google_id = google_id
        if not user_by_email.username and username:
            user_by_email.username = username
        return user_by_email

    user = User(
        email=email,
        username=username,
        password_hash=None,
        github_id=github_id,
        google_id=google_id,
    )
    db.add(user)
    return user


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> User | None:
    statement = select(User).where(User.email == email)
    user = db.scalar(statement)

    if user is None or user.password_hash is None:
        return None

    if not verify_password(password, user.password_hash):
        return None

    return user


def create_password_reset_token(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    user.password_reset_token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    user.password_reset_expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.password_reset_expire_minutes
    )
    db.commit()
    return token


def reset_user_password(db: Session, token: str, password: str) -> None:
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    user = db.scalar(
        select(User).where(User.password_reset_token_hash == token_hash)
    )
    now = datetime.now(timezone.utc)
    expires_at = user.password_reset_expires_at if user is not None else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if (
        user is None
        or expires_at is None
        or expires_at <= now
        or not hmac.compare_digest(user.password_reset_token_hash or "", token_hash)
    ):
        raise InvalidPasswordResetTokenError

    result = db.execute(
        update(User)
        .where(
            User.id == user.id,
            User.password_reset_token_hash == token_hash,
            User.password_reset_expires_at > now,
        )
        .values(
            password_hash=hash_password(password),
            password_reset_token_hash=None,
            password_reset_expires_at=None,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise InvalidPasswordResetTokenError
    db.commit()