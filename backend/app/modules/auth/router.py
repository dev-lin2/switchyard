from datetime import timedelta

from fastapi import APIRouter, Request, Response
from sqlalchemy import delete, func, select

from app.core.config import get_config
from app.core.db import now
from app.core.errors import AppError, not_found
from app.core.limits import login_failures
from app.core.schemas import Id
from app.core.security import hash_password, hash_token, new_token, verify_password
from app.modules.auth.deps import COOKIE, Admin, CurrentUser, Db
from app.modules.auth.models import ApiKey, Session, User
from app.modules.auth.schemas import ApiKeyCreated, ApiKeyIn, ApiKeyOut, LoginIn, UserIn, UserOut, UserPatch
from app.modules.endpoints.models import Model

router = APIRouter(prefix="/api", tags=["auth"])
MAX_FAILURES, FAILURE_WINDOW = 5, 15 * 60


@router.post("/auth/login", response_model=UserOut)
async def login(body: LoginIn, request: Request, response: Response, db: Db):
    bucket = f"{request.client.host if request.client else ''}|{body.email}"
    if login_failures.count(bucket, FAILURE_WINDOW) >= MAX_FAILURES:
        raise AppError(429, "too_many_attempts", "Too many failed sign-ins. Try again in 15 minutes.")
    user = await db.scalar(select(User).where(User.email == body.email))
    if not verify_password(body.password, user.password_hash if user else None) or not user.is_active:
        login_failures.add(bucket)
        raise AppError(401, "wrong_credentials", "The email or password is wrong.")
    login_failures.clear(bucket)

    config, token = get_config(), new_token()
    await db.execute(delete(Session).where(Session.expires_at < now()))
    db.add(
        Session(
            token_hash=hash_token(token),
            user_id=user.id,
            expires_at=now() + timedelta(hours=config.session_hours),
        )
    )
    await db.commit()
    response.set_cookie(
        COOKIE,
        token,
        max_age=config.session_hours * 3600,
        httponly=True,
        samesite="strict",
        secure=config.cookie_secure,
    )
    return user


@router.post("/auth/logout", status_code=204)
async def logout(request: Request, response: Response, _: CurrentUser, db: Db):
    await db.execute(delete(Session).where(Session.token_hash == hash_token(request.cookies[COOKIE])))
    await db.commit()
    response.delete_cookie(COOKIE)


@router.get("/auth/me", response_model=UserOut)
async def me(user: CurrentUser):
    return user


@router.get("/users", response_model=list[UserOut])
async def list_users(_: Admin, db: Db):
    return (await db.scalars(select(User).order_by(User.email))).all()


@router.post("/users", response_model=UserOut, status_code=201)
async def create_user(body: UserIn, _: Admin, db: Db):
    user = User(email=body.email, role=body.role, password_hash=hash_password(body.password))
    db.add(user)
    await db.commit()
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(user_id: Id, body: UserPatch, _: Admin, db: Db):
    user = await db.get(User, user_id)
    if user is None:
        raise not_found("User")
    loses_admin = user.role == "admin" and user.is_active and (body.role == "viewer" or body.is_active is False)
    if loses_admin:
        admins = await db.scalar(select(func.count()).where(User.role == "admin", User.is_active))
        if admins <= 1:
            raise AppError(409, "last_admin", "This is the last active admin. Add another admin first.")
    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.password is not None:
        user.password_hash = hash_password(body.password)
    if body.password is not None or body.is_active is False:
        await db.execute(delete(Session).where(Session.user_id == user.id))
    await db.commit()
    return user


@router.get("/keys", response_model=list[ApiKeyOut])
async def list_keys(_: Admin, db: Db):
    return (await db.scalars(select(ApiKey).order_by(ApiKey.created_at.desc()))).all()


async def _apply_key(db, key: ApiKey, body: ApiKeyIn) -> None:
    models = (await db.scalars(select(Model).where(Model.id.in_(body.model_ids)))).all()
    if len(models) != len(set(body.model_ids)):
        raise not_found("One of the models")
    key.name, key.scopes, key.rate_limit_per_minute = body.name, body.scopes, body.rate_limit_per_minute
    key.models = list(models)


@router.post("/keys", response_model=ApiKeyCreated, status_code=201)
async def create_key(body: ApiKeyIn, _: Admin, db: Db):
    token = new_token("swyd_")
    key = ApiKey(prefix=token[:12], key_hash=hash_token(token))
    await _apply_key(db, key, body)
    db.add(key)
    await db.commit()
    return ApiKeyCreated(**ApiKeyOut.model_validate(key).model_dump(), key=token)


@router.put("/keys/{key_id}", response_model=ApiKeyOut)
async def update_key(key_id: Id, body: ApiKeyIn, _: Admin, db: Db):
    """Changes what a key may do. The key itself stays the same."""
    key = await db.get(ApiKey, key_id)
    if key is None:
        raise not_found("API key")
    if key.revoked_at:
        raise AppError(409, "key_revoked", "This API key is revoked. Create a new one.")
    await _apply_key(db, key, body)
    await db.commit()
    return key


@router.post("/keys/{key_id}/revoke", response_model=ApiKeyOut)
async def revoke_key(key_id: Id, _: Admin, db: Db):
    key = await db.get(ApiKey, key_id)
    if key is None:
        raise not_found("API key")
    key.revoked_at = key.revoked_at or now()
    await db.commit()
    return key
