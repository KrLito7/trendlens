"""Trending radar endpoints for syncing and filtering GitHub repositories."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Query, Request
from pydantic import BaseModel

from app.api.deps import get_repo, get_settings_dep
from app.core.config import Settings
from app.db.repository import Repository
from app.services.github_sync import DEMO_REPOS, fetch_trending

router = APIRouter(prefix="/api/trending", tags=["trending"])


class SyncRequest(BaseModel):
    language: str = ""
    since: str = "daily"
    mode: str = ""


def _run_sync(
    request: Request,
    settings: Settings,
    repo: Repository,
    language: str = "",
    since: str = "daily",
    mode: str = "",
) -> tuple[int, str]:
    if mode.lower() == "demo":
        items = DEMO_REPOS
        source = "demo"
    else:
        items, source = fetch_trending(settings, language=language, since=since)

    count = repo.upsert_repos(items) if items else 0
    request.app.state.last_sync_source = source
    return count, source


@router.get("")
def list_trending(
    request: Request,
    category: str = "",
    language: str = "",
    q: str = "",
    since: str = "daily",
    refresh: bool = False,
    mode: str = "",
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    settings: Settings = Depends(get_settings_dep),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    if mode.lower() == "demo" or refresh or repo.count_repos() == 0:
        _run_sync(
            request=request,
            settings=settings,
            repo=repo,
            language=language,
            since=since,
            mode=mode,
        )

    listing = repo.list_repos(
        category=category.strip(),
        language=language.strip(),
        q=q.strip(),
        limit=limit,
        offset=offset,
    )
    source = getattr(
        request.app.state,
        "last_sync_source",
        "demo" if settings.demo_mode else "cache",
    )
    return {
        **listing,
        "source": source,
        "demo_mode": settings.demo_mode or mode.lower() == "demo",
    }


@router.post("/sync")
def sync_trending(
    request: Request,
    payload: Optional[SyncRequest] = Body(default=None),
    settings: Settings = Depends(get_settings_dep),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    req = payload or SyncRequest()
    synced, source = _run_sync(
        request=request,
        settings=settings,
        repo=repo,
        language=req.language.strip(),
        since=req.since.strip() or "daily",
        mode=req.mode.strip(),
    )
    return {
        "synced": synced,
        "source": source,
        "total": repo.count_repos(),
    }
