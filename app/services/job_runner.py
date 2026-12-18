"""Background asynchronous job runner with per-job SSE event streams."""

from __future__ import annotations

import asyncio
import queue
import threading
import uuid
from typing import Any, AsyncIterator, Dict, List, Optional

from ..core.config import Settings
from ..db.repository import Repository
from .analyzer import analyze_repository
from .github_sync import fetch_repo_context


class JobRunner:
    """Executes repository analysis jobs in background threads and notifies SSE subscribers."""

    def __init__(self, repo: Repository, settings: Settings) -> None:
        self.repo = repo
        self.settings = settings
        self._lock = threading.Lock()
        self._subscribers: Dict[str, List[queue.Queue]] = {}

    def subscribe(self, job_id: str) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=64)
        with self._lock:
            self._subscribers.setdefault(job_id, []).append(q)
        return q

    def unsubscribe(self, job_id: str, q: queue.Queue) -> None:
        with self._lock:
            lst = self._subscribers.get(job_id)
            if lst and q in lst:
                lst.remove(q)
            if lst == []:
                self._subscribers.pop(job_id, None)

    def _emit(self, job_id: str, payload: Dict[str, Any]) -> None:
        with self._lock:
            queues = list(self._subscribers.get(job_id, ()))
        for q in queues:
            try:
                q.put_nowait(payload)
            except queue.Full:
                pass

    def enqueue_analysis(self, full_name: str, requested_by: Optional[int]) -> Dict[str, Any]:
        job_id = uuid.uuid4().hex[:12]
        job = self.repo.create_job(
            job_id=job_id,
            repo_full_name=full_name,
            requested_by=requested_by,
            status="queued",
            progress=5,
            step_message="已加入异步拆解队列",
        )
        t = threading.Thread(target=self._run_job, args=(job_id, full_name), daemon=True)
        t.start()
        return job

    def _update_and_emit(
        self,
        job_id: str,
        status: str,
        progress: int,
        message: str,
        result: Optional[Dict[str, Any]] = None,
        error_message: str = "",
    ) -> None:
        updated = self.repo.update_job(
            job_id=job_id,
            status=status,
            progress=progress,
            step_message=message,
            result=result,
            error_message=error_message,
        )
        if updated:
            self._emit(job_id, updated)

    def _run_job(self, job_id: str, full_name: str) -> None:
        try:
            self._update_and_emit(job_id, "running", 20, f"正在拉取 {full_name} 元信息与目录树…")
            existing = self.repo.get_repo(full_name)
            ctx = fetch_repo_context(full_name, self.settings, existing_repo=existing)

            if existing is None:
                self.repo.upsert_repos(
                    [
                        {
                            "full_name": ctx["full_name"],
                            "description": ctx.get("description", ""),
                            "language": ctx.get("language", ""),
                            "stars": ctx.get("stars", 0),
                            "forks": ctx.get("forks", 0),
                            "today_stars": 0,
                            "readme_excerpt": ctx.get("readme_excerpt", ""),
                            "source_mode": ctx.get("source_mode", "live"),
                        }
                    ]
                )

            self._update_and_emit(job_id, "analyzing", 65, "正在提取 README 与生成四维架构拆解…")
            analysis = analyze_repository(ctx, self.settings)
            self.repo.save_repo_analysis(
                full_name=ctx["full_name"],
                readme_excerpt=ctx.get("readme_excerpt", ""),
                analysis=analysis,
                category=analysis.get("category"),
            )

            self._update_and_emit(
                job_id,
                "completed",
                100,
                f"拆解完成（{analysis.get('mode', 'rule-based')}）",
                result=analysis,
            )
        except Exception as exc:  # noqa: BLE001
            self._update_and_emit(
                job_id,
                "failed",
                100,
                "任务执行失败",
                error_message=f"{type(exc).__name__}: {exc}",
            )

    async def stream_events(self, job_id: str) -> AsyncIterator[Dict[str, Any]]:
        """Yield job snapshots until terminal status."""
        q = self.subscribe(job_id)
        try:
            snap = self.repo.get_job(job_id)
            if snap is None:
                yield {"id": job_id, "status": "not_found", "progress": 100, "step_message": "任务不存在"}
                return
            yield snap
            if snap["status"] in ("completed", "failed"):
                return

            while True:
                try:
                    ev = await asyncio.to_thread(q.get, True, 1.0)
                except queue.Empty:
                    latest = self.repo.get_job(job_id)
                    if latest and latest["status"] in ("completed", "failed"):
                        yield latest
                        return
                    continue
                yield ev
                if ev.get("status") in ("completed", "failed"):
                    return
        finally:
            self.unsubscribe(job_id, q)
