"""Authentication endpoints: register, login, and profile inspection."""

from __future__ import annotations

import sqlite3
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_user, get_repo, get_settings_dep, public_user
from app.core.config import Settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.repository import Repository

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=32)
    email: str = Field(default="", max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    settings: Settings = Depends(get_settings_dep),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    username = payload.username.strip()
    if len(username) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="用户名至少需要 2 个字符")

    try:
        user = repo.create_user(
            username=username,
            email=payload.email.strip(),
            password_hash=hash_password(payload.password),
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="用户名已存在，请直接登录或更换用户名",
        ) from exc

    token = create_access_token(
        user_id=user["id"],
        username=user["username"],
        secret=settings.secret_key,
        ttl_seconds=settings.token_ttl_seconds,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": public_user(user),
    }


@router.post("/login")
def login(
    payload: LoginRequest,
    settings: Settings = Depends(get_settings_dep),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    username = payload.username.strip()
    user = repo.get_user_by_username(username)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )

    token = create_access_token(
        user_id=user["id"],
        username=user["username"],
        secret=settings.secret_key,
        ttl_seconds=settings.token_ttl_seconds,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": public_user(user),
    }


@router.get("/me")
def me(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return {"user": current_user}
