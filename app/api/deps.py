"""Shared FastAPI dependencies and Bearer token authentication helpers."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import Depends, Header, HTTPException, Query, Request, status

from app.core.config import Settings
from app.core.security import decode_access_token
from app.db.repository import Repository
from app.services.job_runner import JobRunner


def public_user(user: Dict[str, Any]) -> Dict[str, Any]:
    """Strip sensitive fields such as password hashes before serializing users."""
    return {k: v for k, v in user.items() if k != "password_hash"}


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_repo(request: Request) -> Repository:
    return request.app.state.repo


def get_job_runner(request: Request) -> JobRunner:
    return request.app.state.job_runner


def _extract_bearer_token(
    authorization: Optional[str],
    token_query: Optional[str],
) -> Optional[str]:
    if authorization:
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() == "bearer" and value.strip():
            return value.strip()
    if token_query and token_query.strip():
        return token_query.strip()
    return None


def get_optional_user(
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
    settings: Settings = Depends(get_settings_dep),
    repo: Repository = Depends(get_repo),
) -> Optional[Dict[str, Any]]:
    raw_token = _extract_bearer_token(authorization, token)
    if not raw_token:
        return None
    payload = decode_access_token(raw_token, settings.secret_key)
    if not payload or "sub" not in payload:
        return None
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        return None
    user = repo.get_user_by_id(user_id)
    return public_user(user) if user else None


def get_current_user(
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录或登录凭证已失效",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
