"""Asynchronous analysis jobs, SSE event streaming, and LLM fallback tests."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import httpx
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.services.analyzer import analyze_repository


def _collect_sse_events(client: TestClient, job_id: str) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    with client.stream("GET", f"/api/jobs/{job_id}/events") as stream:
        assert stream.status_code == 200
        for line in stream.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    return events


def test_analyze_repo_and_stream_sse_completion(client: TestClient) -> None:
    trigger = client.post("/api/repos/browser-use/browser-use/analyze")
    assert trigger.status_code == 202
    job = trigger.json()["job"]
    assert job["repo_full_name"] == "browser-use/browser-use"

    events = _collect_sse_events(client, job["id"])
    assert len(events) >= 1
    terminal = events[-1]
    assert terminal["status"] == "completed"
    assert terminal["progress"] == 100
    result = terminal["result"]
    assert result["what_it_does"]
    assert result["architecture"]
    assert result["tradeoffs"]
    assert isinstance(result["entry_points"], list) and len(result["entry_points"]) >= 1

    detail = client.get("/api/repos/browser-use/browser-use")
    assert detail.status_code == 200
    assert detail.json()["analysis"]["what_it_does"] == result["what_it_does"]


def test_analyze_custom_github_url_and_invalid_input(client: TestClient) -> None:
    bad = client.post("/api/repos/analyze", json={"full_name": "invalid-single-segment"})
    assert bad.status_code == 400

    trigger = client.post(
        "/api/repos/analyze",
        json={"full_name": "https://github.com/custom-org/agent-kit.git"},
    )
    assert trigger.status_code == 202
    job = trigger.json()["job"]
    assert job["repo_full_name"] == "custom-org/agent-kit"

    events = _collect_sse_events(client, job["id"])
    assert events[-1]["status"] == "completed"

    detail = client.get("/api/repos/custom-org/agent-kit")
    assert detail.status_code == 200
    assert detail.json()["analysis"]["what_it_does"]


def test_unknown_job_returns_404_and_terminal_sse(client: TestClient) -> None:
    missing = client.get("/api/jobs/does-not-exist")
    assert missing.status_code == 404

    events = _collect_sse_events(client, "does-not-exist")
    assert len(events) == 1
    assert events[0]["status"] == "not_found"


def test_analyzer_uses_openai_compatible_llm_when_configured() -> None:
    llm_json = {
        "what_it_does": "Lightweight full-stack Trending analyzer.",
        "architecture": "FastAPI backend with SQLite WAL storage and SSE worker.",
        "tradeoffs": "Prefers zero-dependency stdlib + SQLite over heavyweight brokers.",
        "entry_points": ["Add Redis pub/sub backend", "Add OAuth login"],
        "tech_stack": ["Python", "FastAPI", "SQLite"],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-api-key"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(llm_json)}}]},
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    cfg = Settings(
        app_name="TrendLens",
        db_path=":memory:",
        secret_key="x",
        token_ttl_seconds=3600,
        demo_mode=True,
        github_token="",
        llm_api_key="test-api-key",
        llm_base_url="https://api.example.com/v1",
        llm_model="gpt-4o-mini",
    )
    out = analyze_repository(
        {
            "full_name": "KrLito7/trendlens",
            "description": "AI Radar",
            "language": "Python",
            "tree": ["app/", "tests/"],
            "readme_excerpt": "# TrendLens",
        },
        cfg,
        client=mock_client,
    )
    assert out["mode"] == "llm"
    assert out["model"] == "gpt-4o-mini"
    assert out["what_it_does"] == llm_json["what_it_does"]
