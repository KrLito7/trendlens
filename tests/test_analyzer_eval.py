"""Offline 4D evaluation suite for app.services.analyzer.

Dimensions:
D1. Structural completeness (reject partial LLM JSON, clean blank items).
D2. Parser & fallback robustness (surrounding braces, code fences, 429/500/timeout).
D3. Tech-stack precision (distinguish tree strong signals vs negated README text).
D4. Real demo-data regression & minimal empty-input boundary.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import httpx
import pytest

from app.core.config import Settings
from app.services.analyzer import _parse_llm_json, analyze_repository, rule_based_analysis
from app.services.github_sync import DEMO_REPOS

DEMO_DATA_PATH = Path(__file__).resolve().parent.parent / "dist" / "demo-data.json"


def _llm_settings() -> Settings:
    return Settings(
        app_name="TrendLens",
        db_path=":memory:",
        secret_key="eval-secret",
        token_ttl_seconds=3600,
        demo_mode=True,
        github_token="",
        llm_api_key="test-eval-key",
        llm_base_url="https://api.example.com/v1",
        llm_model="gpt-4o-mini",
    )


def _mock_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _sample_ctx() -> Dict[str, Any]:
    return {
        "full_name": "acme/demo-agent",
        "description": "Minimal Python agent runner",
        "language": "Python",
        "tree": ["app/", "tests/"],
        "readme_excerpt": "# demo-agent\n\nSimple runner for tasks.",
    }


def _assert_complete_schema(out: Dict[str, Any]) -> None:
    for key in ("what_it_does", "architecture", "tradeoffs"):
        assert isinstance(out.get(key), str) and out[key].strip(), f"empty {key}: {out}"
    entries = out.get("entry_points")
    assert isinstance(entries, list) and len(entries) >= 1, f"invalid entry_points: {out}"
    assert all(isinstance(x, str) and x.strip() for x in entries), f"blank entry_point: {out}"
    assert isinstance(out.get("tech_stack"), list)
    assert out.get("category")
    assert out.get("mode") in {"llm", "rule-based"}
    assert out.get("model")


# ------------------------------------------------------------------ D1: completeness

@pytest.mark.parametrize(
    "payload",
    [
        {"what_it_does": "Only title"},
        {
            "what_it_does": "Title",
            "architecture": "   ",
            "tradeoffs": "Balanced",
            "entry_points": ["Add tests"],
        },
        {
            "what_it_does": "Title",
            "architecture": "Layered",
            "tradeoffs": "",
            "entry_points": ["Add tests"],
        },
        {
            "what_it_does": "Title",
            "architecture": "Layered",
            "tradeoffs": "Balanced",
            "entry_points": ["  ", ""],
        },
    ],
)
def test_d1_partial_llm_json_is_rejected_and_falls_back(payload: Dict[str, Any]) -> None:
    assert _parse_llm_json(json.dumps(payload, ensure_ascii=False)) is None

    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}]},
        )

    out = analyze_repository(_sample_ctx(), _llm_settings(), client=_mock_client(handler))
    assert out["mode"] == "rule-based"
    _assert_complete_schema(out)


def test_d1_blank_items_in_lists_are_stripped() -> None:
    raw = json.dumps(
        {
            "what_it_does": "Fast CLI tool.",
            "architecture": "Single-package parser and renderer.",
            "tradeoffs": "Low dependency footprint over plugin richness.",
            "entry_points": [" ", "Add JSON export", "", "Add benchmarks"],
            "tech_stack": ["Python", "  ", "SQLite"],
        },
        ensure_ascii=False,
    )
    parsed = _parse_llm_json(raw)
    assert parsed is not None
    assert parsed["entry_points"] == ["Add JSON export", "Add benchmarks"]
    assert parsed["tech_stack"] == ["Python", "SQLite"]


# ------------------------------------------------------------------ D2: parser & fallback

def test_d2_json_with_surrounding_braces_in_prose_is_parsed() -> None:
    valid_obj = {
        "what_it_does": "Streamlined Trending analyzer.",
        "architecture": "FastAPI service with SQLite storage.",
        "tradeoffs": "Simple deployment over distributed scaling.",
        "entry_points": ["Add Redis queue", "Add webhook notifier"],
        "tech_stack": ["Python", "FastAPI"],
    }
    raw = f"说明：以下为严格 {{JSON}} 格式结果，无额外字段：\n{json.dumps(valid_obj, ensure_ascii=False)}\n注：字段含义见 {{schema}}。"
    parsed = _parse_llm_json(raw)
    assert parsed is not None
    assert parsed["what_it_does"] == valid_obj["what_it_does"]
    assert parsed["entry_points"] == valid_obj["entry_points"]


def test_d2_json_inside_markdown_code_fence_is_parsed() -> None:
    raw = (
        "结果如下：\n```json\n"
        + json.dumps(
            {
                "what_it_does": "Compact parser.",
                "architecture": "Tokeniser + AST builder.",
                "tradeoffs": "Speed over exhaustive diagnostics.",
                "entry_points": ["Add streaming mode"],
                "tech_stack": ["Rust"],
            },
            ensure_ascii=False,
        )
        + "\n```"
    )
    parsed = _parse_llm_json(raw)
    assert parsed is not None
    assert parsed["tech_stack"] == ["Rust"]


@pytest.mark.parametrize("status_code", [429, 500, 503])
def test_d2_http_errors_fall_back_gracefully(status_code: int) -> None:
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"error": "unavailable"})

    out = analyze_repository(_sample_ctx(), _llm_settings(), client=_mock_client(handler))
    assert out["mode"] == "rule-based"
    _assert_complete_schema(out)


def test_d2_timeout_and_malformed_body_fall_back_gracefully() -> None:
    def timeout_handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=req)

    def bad_json_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "not json {broken"}}]})

    for h in (timeout_handler, bad_json_handler):
        out = analyze_repository(_sample_ctx(), _llm_settings(), client=_mock_client(h))
        assert out["mode"] == "rule-based"
        _assert_complete_schema(out)


# ------------------------------------------------------------------ D3: tech stack precision

def test_d3_negated_readme_mentions_do_not_pollute_tech_stack() -> None:
    ctx = {
        "full_name": "acme/lite-cli",
        "description": "Lightweight local indexer",
        "language": "Python",
        "tree": ["src/", "tests/", "pyproject.toml"],
        "readme_excerpt": (
            "# lite-cli\n\n"
            "Runs locally without Docker. We migrated off React and replaced Playwright "
            "with simple HTTP checks. 不依赖 PyTorch，无需 Redis。\n"
        ),
    }
    out = rule_based_analysis(ctx)
    stack = set(out["tech_stack"])
    assert "Python" in stack
    assert "Docker" not in stack, f"false positive Docker: {stack}"
    assert "React / TypeScript" not in stack, f"false positive React: {stack}"
    assert "Playwright" not in stack, f"false positive Playwright: {stack}"
    assert "PyTorch / CUDA" not in stack, f"false positive PyTorch: {stack}"


def test_d3_tree_strong_signals_still_detected() -> None:
    ctx = {
        "full_name": "acme/container-app",
        "description": "Service demo",
        "language": "Python",
        "tree": ["Dockerfile", "docker-compose.yml", "app/", "tests/"],
        "readme_excerpt": "Works locally without Docker if you run uvicorn directly.",
    }
    out = rule_based_analysis(ctx)
    stack = set(out["tech_stack"])
    assert "Docker" in stack
    assert "Automated Tests" in stack


# ------------------------------------------------------------------ D4: real samples & empty input

def test_d4_demo_data_real_samples_pass_schema() -> None:
    if DEMO_DATA_PATH.exists():
        items = json.loads(DEMO_DATA_PATH.read_text(encoding="utf-8"))["items"]
    else:
        items = [dict(x) for x in DEMO_REPOS]
    assert len(items) == 7
    for item in items:
        out = rule_based_analysis(item)
        _assert_complete_schema(out)
        assert out["mode"] == "rule-based"


def test_d4_empty_minimal_repo_does_not_hallucinate_structure() -> None:
    out = rule_based_analysis(
        {
            "full_name": "acme/empty-repo",
            "description": "",
            "language": "",
            "tree": [],
            "readme_excerpt": "",
        }
    )
    _assert_complete_schema(out)
    assert "顶层结构包含" not in out["architecture"]
    assert "acme/empty-repo" in out["what_it_does"]
