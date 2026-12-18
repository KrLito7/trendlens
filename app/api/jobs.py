"""Background analysis job inspection and Server-Sent Events (SSE) stream."""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, Dict

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.api.deps import get_job_runner, get_repo
from app.db.repository import Repository
from app.services.job_runner import JobRunner

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("")
def list_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    return {"items": repo.list_jobs(limit=limit)}


@router.get("/{job_id}")
def get_job_status(
    job_id: str,
    repo: Repository = Depends(get_repo),
) -> Dict[str, Any]:
    job = repo.get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="分析任务不存在")
    return job


@router.get("/{job_id}/events")
async def stream_job_events(
    job_id: str,
    runner: JobRunner = Depends(get_job_runner),
) -> StreamingResponse:
    async def event_generator() -> AsyncIterator[str]:
        async for evt in runner.stream_events(job_id):
            payload = json.dumps(evt, ensure_ascii=False)
            yield f"event: progress\ndata: {payload}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
