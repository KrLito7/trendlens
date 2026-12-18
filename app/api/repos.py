"""Repository inspection and asynchronous AI architecture analysis triggers."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import get_job_runner, get_optional_user, get_repo
from app.db.repository import Repository
from app.services.job_runner import JobRunner

router = APIRouter(prefix="/api/repos", tags=["repos"])

_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class CustomAnalyzeRequest(BaseModel):
    full_name: str = Field(..., min_length=3, max_length=200)


def _normalize_repo_name(raw: str) -> str:
    cleaned = raw.strip()
    cleaned = re.sub(r"^https?://github\.com/", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.strip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    parts = [p for p in cleaned.split("/") if p]
    if len(parts) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请输入有效的 owner/repo 格式或 GitHub 仓库地址",
        )
    owner, name = parts[0], parts[1]
    _validate_segment(owner)
    _validate_segment(name)
    return f"{owner}/{name}"


def _validate_segment(segment: str) -> None:
    if not _SEGMENT_RE.match(segment) or segment in {".", ".."}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="仓库路径包含非法字符",
        )


@router.post("/analyze", status_code=status.HTTP_202_ACCEPTED)
def analyze_custom_repo(
    payload: CustomAnalyzeRequest,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    runner: JobRunner = Depends(get_job_runner),
) -> Dict[str, Any]:
    full_name = _normalize_repo_name(payload.full_name)
    job = runner.enqueue_analysis(full_name, requested_by=user["id"] if user else None)
    return {"job": job}


@router.get("/{owner}/{name}")
def get_repository_detail(
    owner: str,
    name: str,
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    _validate_segment(owner)
    _validate_segment(name)
    item = repo.get_repo(f"{owner}/{name}")
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到该仓库，请先从榜单同步或发起架构拆解",
        )
    return item


@router.post("/{owner}/{name}/analyze", status_code=status.HTTP_202_ACCEPTED)
def analyze_repository_job(
    owner: str,
    name: str,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    runner: JobRunner = Depends(get_job_runner),
) -> Dict[str, Any]:
    _validate_segment(owner)
    _validate_segment(name)
    full_name = f"{owner}/{name}"
    job = runner.enqueue_analysis(full_name, requested_by=user["id"] if user else None)
    return {"job": job}
