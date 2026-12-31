"""Two separate ways in: people use a session cookie, apps use an API key."""

from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db, now
from app.core.errors import AppError
from app.core.limits import api_key_requests
from app.core.security import hash_token
from app.modules.auth.models import ApiKey, Session, User

COOKIE = "gateway_session"
Db = Annotated[AsyncSession, Depends(get_db)]


async def current_user(request: Request, db: Db) -> User:
    # Browsers cannot send a custom header cross-site without CORS, which blocks CSRF.
    if request.method not in ("GET", "HEAD") and "x-requested-with" not in request.headers:
        raise AppError(403, "csrf", "Missing X-Requested-With header.")
    token = request.cookies.get(COOKIE)
    user = None
    if token:
        user = await db.scalar(
            select(User)
            .join(Session, Session.user_id == User.id)
            .where(Session.token_hash == hash_token(token), Session.expires_at > now(), User.is_active)
        )
    if user is None:
        raise AppError(401, "not_signed_in", "Please sign in.")
    return user


async def require_admin(user: Annotated[User, Depends(current_user)]) -> User:
    if user.role != "admin":
        raise AppError(403, "admin_only", "Only an admin can do this.")
    return user


def require_scope(*scopes: str):
    """The key needs at least one of these. With none given, any valid key passes."""

    async def dependency(request: Request, db: Db) -> ApiKey:
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer":
            token = request.headers.get("x-api-key", "")
        key = None
        if token:
            key = await db.scalar(
                select(ApiKey).where(ApiKey.key_hash == hash_token(token.strip()), ApiKey.revoked_at.is_(None))
            )
        if key is None:
            raise AppError(401, "invalid_api_key", "The API key is missing, wrong or revoked.")
        if scopes and not set(scopes) & set(key.scopes):
            raise AppError(403, "scope_denied", f"This API key is not allowed to use '{scopes[0]}'.")
        bucket = str(key.id)
        if api_key_requests.count(bucket, 60) >= key.rate_limit_per_minute:
            raise AppError(429, "rate_limited", "Too many requests for this API key. Try again in a minute.")
        api_key_requests.add(bucket)
        if key.last_used_at is None or now() - key.last_used_at > timedelta(minutes=1):
            key.last_used_at = now()
        await db.commit()
        return key

    return dependency


CurrentUser = Annotated[User, Depends(current_user)]
Admin = Annotated[User, Depends(require_admin)]
