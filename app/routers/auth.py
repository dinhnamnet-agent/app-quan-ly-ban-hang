from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from app.config import IS_VERCEL
from app.db.database import get_db
from app.db.repositories import UserRepository
from app.schemas.models import ChangePasswordRequest, LoginRequest
from app.services.auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    create_session_token,
    get_optional_user,
    require_user,
)

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.get("/me")
def get_me(user: dict | None = Depends(get_optional_user)):
    return {"authenticated": bool(user), "user": user}


@router.post("/login")
def login(payload: LoginRequest, response: Response):
    db = get_db()
    repo = UserRepository(db)
    user = repo.authenticate(payload.username, payload.password)
    token = create_session_token(db, user)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=IS_VERCEL,
        max_age=SESSION_TTL_SECONDS,
        path="/",
    )
    return {"status": "ok", "user": user}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"status": "logged_out"}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: dict = Depends(require_user),
):
    repo = UserRepository(get_db())
    repo.change_own_password(
        int(user["id"]), payload.current_password, payload.new_password
    )
    return {"status": "password_changed"}
