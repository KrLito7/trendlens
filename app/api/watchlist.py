"""Authenticated watchlist and Markdown study notes endpoints."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_user, get_repo
from app.db.repository import Repository

router = APIRouter(prefix="/api", tags=["watchlist"])

ALLOWED_STATUSES = {"todo", "reading", "mastered"}


class WatchlistCreate(BaseModel):
    repo_full_name: str = Field(..., min_length=3, max_length=160)
    study_status: str = Field(default="todo")


class WatchlistUpdate(BaseModel):
    study_status: str


class NoteCreate(BaseModel):
    title: str = Field(default="", max_length=120)
    content_md: str = Field(..., min_length=1, max_length=20000)


class NoteUpdate(BaseModel):
    title: str = Field(default="", max_length=120)
    content_md: str = Field(..., min_length=1, max_length=20000)


def _validate_status(value: str) -> str:
    cleaned = value.strip().lower()
    if cleaned not in ALLOWED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="学习状态必须是 todo、reading 或 mastered",
        )
    return cleaned


@router.get("/watchlist")
def list_watchlist(
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    return {"items": repo.list_watchlist(current_user["id"])}


@router.post("/watchlist", status_code=status.HTTP_201_CREATED)
def add_watchlist_item(
    payload: WatchlistCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    study_status = _validate_status(payload.study_status)
    item = repo.add_watchlist(
        user_id=current_user["id"],
        repo_full_name=payload.repo_full_name.strip(),
        study_status=study_status,
    )
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="仓库尚未入库，请先从榜单选择或发起拆解",
        )
    return {"item": item}


@router.patch("/watchlist/{item_id}")
def update_watchlist_item(
    item_id: int,
    payload: WatchlistUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    study_status = _validate_status(payload.study_status)
    item = repo.update_watchlist_status(current_user["id"], item_id, study_status)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="收藏记录不存在")
    return {"item": item}


@router.delete("/watchlist/{item_id}")
def delete_watchlist_item(
    item_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    deleted = repo.delete_watchlist(current_user["id"], item_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="收藏记录不存在")
    return {"deleted": True, "id": item_id}


@router.get("/watchlist/{item_id}/notes")
def list_watchlist_notes(
    item_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    notes = repo.list_notes(current_user["id"], item_id)
    if notes is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="收藏记录不存在")
    return {"items": notes}


@router.post("/watchlist/{item_id}/notes", status_code=status.HTTP_201_CREATED)
def create_watchlist_note(
    item_id: int,
    payload: NoteCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    note = repo.create_note(
        user_id=current_user["id"],
        item_id=item_id,
        title=payload.title.strip() or "架构学习笔记",
        content_md=payload.content_md.strip(),
    )
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="收藏记录不存在")
    return {"note": note}


@router.patch("/notes/{note_id}")
def update_study_note(
    note_id: int,
    payload: NoteUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    note = repo.update_note(
        user_id=current_user["id"],
        note_id=note_id,
        title=payload.title.strip() or "架构学习笔记",
        content_md=payload.content_md.strip(),
    )
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="学习笔记不存在")
    return {"note": note}


@router.delete("/notes/{note_id}")
def delete_study_note(
    note_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    deleted = repo.delete_note(current_user["id"], note_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="学习笔记不存在")
    return {"deleted": True, "id": note_id}
