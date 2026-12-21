"""FastAPI application factory and static SPA entrypoint for TrendLens."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Dict, Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api import auth, jobs, repos, trending, watchlist
from app.core.config import Settings, get_settings
from app.db.database import init_db
from app.db.repository import Repository
from app.services.analyzer import rule_based_analysis
from app.services.github_sync import DEMO_REPOS, fetch_trending
from app.services.job_runner import JobRunner

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    cfg = settings or get_settings()
    init_db(cfg.db_path)
    repo = Repository(cfg.db_path)
    runner = JobRunner(repo=repo, settings=cfg)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        if app_instance.state.repo.count_repos() == 0:
            items, source = fetch_trending(app_instance.state.settings)
            if items:
                app_instance.state.repo.upsert_repos(items)
                demo_trees = {d["full_name"]: d.get("tree", []) for d in DEMO_REPOS}
                for item in items[:2]:
                    ctx = {**item, "tree": item.get("tree") or demo_trees.get(item["full_name"], [])}
                    app_instance.state.repo.save_repo_analysis(
                        item["full_name"],
                        item.get("readme_excerpt", ""),
                        rule_based_analysis(ctx),
                    )
            app_instance.state.last_sync_source = source
        else:
            top = app_instance.state.repo.list_repos(limit=1)["items"]
            if top and not top[0].get("analysis") and top[0].get("readme_excerpt"):
                demo_trees = {d["full_name"]: d.get("tree", []) for d in DEMO_REPOS}
                first = top[0]
                ctx = {**first, "tree": demo_trees.get(first["full_name"], [])}
                app_instance.state.repo.save_repo_analysis(
                    first["full_name"],
                    first.get("readme_excerpt", ""),
                    rule_based_analysis(ctx),
                )
        yield

    application = FastAPI(
        title=cfg.app_name,
        version=__version__,
        description="GitHub Trending AI Radar & Repository Architecture Analyzer",
        lifespan=lifespan,
    )

    application.state.settings = cfg
    application.state.repo = repo
    application.state.job_runner = runner
    application.state.last_sync_source = "demo" if cfg.demo_mode else "cache"

    @application.get("/api/health", tags=["system"])
    def healthcheck() -> Dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "demo_mode": cfg.demo_mode,
            "llm_configured": bool(cfg.llm_api_key),
            "repos": repo.count_repos(),
        }

    application.include_router(auth.router)
    application.include_router(trending.router)
    application.include_router(repos.router)
    application.include_router(jobs.router)
    application.include_router(watchlist.router)

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @application.get("/", include_in_schema=False)
    def serve_spa() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return application


app = create_app()
