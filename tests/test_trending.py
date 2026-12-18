"""GitHub Trending scraper, category classification, and radar filtering tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.github_sync import parse_trending_html


SAMPLE_TRENDING_HTML = """
<article class="Box-row">
  <h2 class="h3 lh-condensed">
    <a href="/acme-ai/agent-orchestrator">
      <span>acme-ai /</span> agent-orchestrator
    </a>
  </h2>
  <p class="col-9 color-fg-muted my-1 pr-4">
    Multi-agent MCP workflow runner for developer automation.
  </p>
  <div class="f6 color-fg-muted mt-2">
    <span itemprop="programmingLanguage">Python</span>
    <a href="/acme-ai/agent-orchestrator/stargazers">12,345</a>
    <a href="/acme-ai/agent-orchestrator/forks">1,230</a>
    <span class="d-inline-block float-sm-right">456 stars today</span>
  </div>
</article>
"""


def test_parse_trending_html_extracts_fields_and_category() -> None:
    items = parse_trending_html(SAMPLE_TRENDING_HTML)
    assert len(items) == 1
    repo = items[0]
    assert repo["full_name"] == "acme-ai/agent-orchestrator"
    assert repo["owner"] == "acme-ai"
    assert repo["name"] == "agent-orchestrator"
    assert repo["language"] == "Python"
    assert repo["stars"] == 12345
    assert repo["forks"] == 1230
    assert repo["today_stars"] == 456
    assert repo["category"] == "Agent / Workflow"


def test_trending_seeds_and_filters(client: TestClient) -> None:
    resp = client.get("/api/trending")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 7
    assert data["source"] == "demo"
    names = {item["full_name"] for item in data["items"]}
    assert "browser-use/browser-use" in names
    assert "KrLito7/memloom" in names

    by_cat = client.get("/api/trending", params={"category": "Inference / Local AI"})
    assert by_cat.status_code == 200
    assert by_cat.json()["total"] >= 2
    assert all(i["category"] == "Inference / Local AI" for i in by_cat.json()["items"])

    by_lang = client.get("/api/trending", params={"language": "C++"})
    assert by_lang.status_code == 200
    assert any(i["full_name"] == "ggerganov/llama.cpp" for i in by_lang.json()["items"])

    by_query = client.get("/api/trending", params={"q": "llama"})
    assert by_query.status_code == 200
    assert any(i["full_name"] == "ggerganov/llama.cpp" for i in by_query.json()["items"])


def test_sync_health_and_spa_root(client: TestClient) -> None:
    sync_resp = client.post("/api/trending/sync", json={"mode": "demo"})
    assert sync_resp.status_code == 200
    assert sync_resp.json()["synced"] >= 7
    assert sync_resp.json()["source"] == "demo"

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    home = client.get("/")
    assert home.status_code == 200
    assert "TrendLens" in home.text
