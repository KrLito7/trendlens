"""GitHub Trending scraper, repository metadata fetcher, and offline demo seeds."""

from __future__ import annotations

import base64
import html
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..core.config import Settings

_CATEGORY_RULES: List[Tuple[str, Tuple[str, ...]]] = [
    ("Agent / Workflow", ("agent", "mcp", "workflow", "orchestr", "autogen", "crew", "langgraph", "browser-use", "claude", "codex")),
    ("Inference / Local AI", ("inference", "llama", "vllm", "gguf", "ollama", "quantiz", "cuda", "tensor", "runtime", "engine")),
    ("AI Frontend / UI", ("webui", "frontend", "react", "next.js", "svelte", "canvas", "dashboard", "chat ui", "copilot")),
    ("DevTools / CLI", ("cli", "terminal", "obsidian", "devtools", "sdk", "linter", "package manager", "memory", "vault")),
]

DEMO_REPOS: List[Dict[str, Any]] = [
    {
        "full_name": "browser-use/browser-use",
        "owner": "browser-use",
        "name": "browser-use",
        "description": "Make websites accessible for AI agents with structured DOM actions and multi-step planning.",
        "language": "Python",
        "stars": 54200,
        "forks": 5800,
        "today_stars": 640,
        "category": "Agent / Workflow",
        "url": "https://github.com/browser-use/browser-use",
        "source_mode": "demo",
        "readme_excerpt": "# browser-use\n\nConnects LLMs to Chromium via Playwright. Exposes interactive DOM element indexing, vision fallback, action registry, and session state persistence.\n\n## Architecture\n- Agent loop: planner + memory + structured tool actions\n- Browser context: Playwright page controller with indexed bounding boxes\n- Tradeoff: prioritizes general DOM adaptability over site-specific API speed.",
        "tree": ["pyproject.toml", "browser_use/", "examples/", "tests/", "Dockerfile"],
    },
    {
        "full_name": "vllm-project/vllm",
        "owner": "vllm-project",
        "name": "vllm",
        "description": "High-throughput and memory-efficient inference and serving engine for LLMs using PagedAttention.",
        "language": "Python",
        "stars": 41800,
        "forks": 6300,
        "today_stars": 410,
        "category": "Inference / Local AI",
        "url": "https://github.com/vllm-project/vllm",
        "source_mode": "demo",
        "readme_excerpt": "# vLLM\n\nFast and easy-to-use library for LLM inference and serving.\n\n## Core Design\n- PagedAttention KV-cache allocator eliminates memory fragmentation\n- Continuous batching + OpenAI-compatible FastAPI server\n- CUDA/ROCm custom kernels; heavy build footprint compared to single-binary GGUF runners.",
        "tree": ["pyproject.toml", "CMakeLists.txt", "csrc/", "vllm/", "tests/", "Dockerfile"],
    },
    {
        "full_name": "ggerganov/llama.cpp",
        "owner": "ggerganov",
        "name": "llama.cpp",
        "description": "LLM inference in C/C++ with minimal setup and wide hardware quantization support.",
        "language": "C++",
        "stars": 74900,
        "forks": 10800,
        "today_stars": 380,
        "category": "Inference / Local AI",
        "url": "https://github.com/ggerganov/llama.cpp",
        "source_mode": "demo",
        "readme_excerpt": "# llama.cpp\n\nPort of LLaMA and modern transformers in pure C/C++ with integer quantization (GGUF).\n\n## Architecture\n- ggml tensor graph execution backend across CPU/Metal/CUDA/Vulkan\n- Zero Python runtime dependency for local CLI & HTTP server\n- Tradeoff: optimizes single-node portability and low VRAM rather than massive multi-GPU cluster batching.",
        "tree": ["CMakeLists.txt", "ggml/", "src/", "examples/server/", "tests/"],
    },
    {
        "full_name": "modelcontextprotocol/servers",
        "owner": "modelcontextprotocol",
        "name": "servers",
        "description": "Reference Model Context Protocol (MCP) servers giving AI clients standardized tools and resources.",
        "language": "TypeScript",
        "stars": 28400,
        "forks": 3100,
        "today_stars": 520,
        "category": "Agent / Workflow",
        "url": "https://github.com/modelcontextprotocol/servers",
        "source_mode": "demo",
        "readme_excerpt": "# Model Context Protocol Servers\n\nStandardized stdio/SSE tool servers for filesystems, git, databases, and web fetch.\n\n## Architecture\n- JSON-RPC 2.0 capability negotiation\n- Isolated per-server transport boundaries\n- Tradeoff: clean tool portability across hosts vs per-server process overhead.",
        "tree": ["package.json", "src/", "scripts/", "README.md"],
    },
    {
        "full_name": "open-webui/open-webui",
        "owner": "open-webui",
        "name": "open-webui",
        "description": "Extensible, self-hosted AI web interface supporting Ollama, OpenAI-compatible APIs, and RAG.",
        "language": "Python",
        "stars": 63500,
        "forks": 7700,
        "today_stars": 490,
        "category": "AI Frontend / UI",
        "url": "https://github.com/open-webui/open-webui",
        "source_mode": "demo",
        "readme_excerpt": "# Open WebUI\n\nSelf-hosted AI interface with streaming chat, local RAG pipelines, role-based access, and plugin hooks.\n\n## Architecture\n- SvelteKit frontend + FastAPI/WebSocket backend\n- Pluggable vector DB and model adapters\n- Tradeoff: feature-rich monolith vs lightweight embeddable SDK.",
        "tree": ["package.json", "backend/", "src/", "Dockerfile", "docker-compose.yaml"],
    },
    {
        "full_name": "astral-sh/uv",
        "owner": "astral-sh",
        "name": "uv",
        "description": "An extremely fast Python package and project manager written in Rust.",
        "language": "Rust",
        "stars": 42100,
        "forks": 1200,
        "today_stars": 350,
        "category": "DevTools / CLI",
        "url": "https://github.com/astral-sh/uv",
        "source_mode": "demo",
        "readme_excerpt": "# uv\n\nSingle-binary Python toolchain replacing pip, virtualenv, and pyenv with global content-addressed cache.\n\n## Architecture\n- PubGrub dependency solver in Rust + zero-copy hardlink cache\n- Tradeoff: native binary speed vs complex edge-case legacy setup.py compatibility.",
        "tree": ["Cargo.toml", "crates/", "docs/", "tests/"],
    },
    {
        "full_name": "KrLito7/memloom",
        "owner": "KrLito7",
        "name": "memloom",
        "description": "Turn local AI coding sessions into a navigable Obsidian memory vault and local web explorer. Zero deps.",
        "language": "Python",
        "stars": 1,
        "forks": 0,
        "today_stars": 1,
        "category": "DevTools / CLI",
        "url": "https://github.com/KrLito7/memloom",
        "source_mode": "demo",
        "readme_excerpt": "# memloom\n\nReads local DSH / Claude Code / Codex / Antigravity session logs into an idempotent Obsidian vault and serves a zero-dep local search UI.\n\n## Architecture\n- Adapter contract + Union-Find workspace clustering + deterministic rule extraction\n- Tradeoff: pure Python stdlib portability and byte-identical builds over heavy embedding pipelines.",
        "tree": ["pyproject.toml", "memloom/", "tests/", "tools/preflight.py", ".github/workflows/ci.yml"],
    },
]

_ARTICLE_RE = re.compile(r"<article\b[^>]*class=\"[^\"]*Box-row[^\"]*\"[^>]*>(.*?)</article>", re.S)
_REPO_HREF_RE = re.compile(r"<h2[^>]*>.*?<a[^>]*href=\"/([^/\"]+/[^/\"]+)\"", re.S)
_DESC_RE = re.compile(r"<p\b[^>]*class=\"[^\"]*col-9[^\"]*\"[^>]*>(.*?)</p>", re.S)
_LANG_RE = re.compile(r"itemprop=\"programmingLanguage\"[^>]*>(.*?)</span>", re.S)
_STARS_LINK_RE = re.compile(r"href=\"/[^/\"]+/[^/\"]+/stargazers\"[^>]*>(.*?)</a>", re.S)
_FORKS_LINK_RE = re.compile(r"href=\"/[^/\"]+/[^/\"]+/forks\"[^>]*>(.*?)</a>", re.S)
_TODAY_RE = re.compile(r"([\d,]+)\s+stars\s+(?:today|this week|this month)", re.I)
_TAG_RE = re.compile(r"<[^>]+>")


def classify_repo(full_name: str, description: str = "", language: str = "") -> str:
    hay = f"{full_name} {description} {language}".lower()
    for category, keywords in _CATEGORY_RULES:
        if any(kw in hay for kw in keywords):
            return category
    return "AI / Tooling"


def _strip_tags(raw: str) -> str:
    clean = _TAG_RE.sub(" ", raw or "")
    return " ".join(html.unescape(clean).split())


def _parse_int(raw: str) -> int:
    digits = re.sub(r"[^\d]", "", raw or "")
    return int(digits) if digits else 0


def parse_trending_html(page_html: str) -> List[Dict[str, Any]]:
    """Parse GitHub Trending ``<article class="Box-row">`` entries."""
    out: List[Dict[str, Any]] = []
    for m in _ARTICLE_RE.finditer(page_html or ""):
        block = m.group(1)
        hm = _REPO_HREF_RE.search(block)
        if not hm:
            continue
        full_name = hm.group(1).strip()
        if "/" not in full_name:
            continue
        owner, name = full_name.split("/", 1)
        dm = _DESC_RE.search(block)
        lm = _LANG_RE.search(block)
        sm = _STARS_LINK_RE.search(block)
        fm = _FORKS_LINK_RE.search(block)
        tm = _TODAY_RE.search(block)

        desc = _strip_tags(dm.group(1)) if dm else ""
        lang = _strip_tags(lm.group(1)) if lm else ""
        stars = _parse_int(_strip_tags(sm.group(1))) if sm else 0
        forks = _parse_int(_strip_tags(fm.group(1))) if fm else 0
        today = _parse_int(tm.group(1)) if tm else 0

        out.append(
            {
                "full_name": full_name,
                "owner": owner,
                "name": name,
                "description": desc,
                "language": lang,
                "stars": stars,
                "forks": forks,
                "today_stars": today,
                "category": classify_repo(full_name, desc, lang),
                "url": f"https://github.com/{full_name}",
                "source_mode": "live",
            }
        )
    return out


def fetch_trending(
    settings: Settings,
    language: str = "",
    since: str = "daily",
    client: Optional[httpx.Client] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """Fetch GitHub Trending repositories; falls back to curated seed data when offline."""
    if settings.demo_mode:
        items = [dict(x) for x in DEMO_REPOS]
        if language and language.lower() != "all":
            items = [x for x in items if x["language"].lower() == language.lower()]
        return items, "demo"

    lang_path = f"/{language.strip().lower()}" if language and language.lower() != "all" else ""
    url = f"https://github.com/trending{lang_path}?since={since}"
    headers = {"User-Agent": "TrendLens/0.1 (+https://github.com/KrLito7)"}

    try:
        if client is not None:
            resp = client.get(url, headers=headers, timeout=8.0, follow_redirects=True)
        else:
            resp = httpx.get(url, headers=headers, timeout=8.0, follow_redirects=True)
        if resp.status_code == 200:
            parsed = parse_trending_html(resp.text)
            if parsed:
                return parsed, "live"
    except httpx.HTTPError:
        pass

    items = [dict(x) for x in DEMO_REPOS]
    if language and language.lower() != "all":
        items = [x for x in items if x["language"].lower() == language.lower()]
    return items, "demo_fallback"


def fetch_repo_context(
    full_name: str,
    settings: Settings,
    existing_repo: Optional[Dict[str, Any]] = None,
    client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    """Gather repo metadata, top-level tree, and README excerpt for analysis."""
    for demo in DEMO_REPOS:
        if demo["full_name"].lower() == full_name.lower() and settings.demo_mode:
            return {
                "full_name": demo["full_name"],
                "description": demo["description"],
                "language": demo["language"],
                "stars": demo["stars"],
                "forks": demo["forks"],
                "readme_excerpt": demo["readme_excerpt"],
                "tree": demo.get("tree", []),
                "source_mode": "demo",
            }

    if not settings.demo_mode:
        headers = {
            "User-Agent": "TrendLens/0.1",
            "Accept": "application/vnd.github+json",
        }
        if settings.github_token:
            headers["Authorization"] = f"Bearer {settings.github_token}"

        def _get(u: str) -> Optional[httpx.Response]:
            if client is not None:
                return client.get(u, headers=headers, timeout=8.0, follow_redirects=True)
            return httpx.get(u, headers=headers, timeout=8.0, follow_redirects=True)

        try:
            meta_resp = _get(f"https://api.github.com/repos/{full_name}")
            if meta_resp is not None and meta_resp.status_code == 200:
                meta = meta_resp.json()
                readme_text = ""
                r_resp = _get(f"https://api.github.com/repos/{full_name}/readme")
                if r_resp is not None and r_resp.status_code == 200:
                    r_data = r_resp.json()
                    if r_data.get("encoding") == "base64" and r_data.get("content"):
                        readme_text = base64.b64decode(r_data["content"]).decode("utf-8", errors="replace")
                tree: List[str] = []
                c_resp = _get(f"https://api.github.com/repos/{full_name}/contents")
                if c_resp is not None and c_resp.status_code == 200:
                    c_data = c_resp.json()
                    if isinstance(c_data, list):
                        tree = [
                            (x.get("name", "") + ("/" if x.get("type") == "dir" else ""))
                            for x in c_data[:25]
                            if isinstance(x, dict)
                        ]
                return {
                    "full_name": meta.get("full_name") or full_name,
                    "description": meta.get("description") or (existing_repo or {}).get("description", ""),
                    "language": meta.get("language") or (existing_repo or {}).get("language", ""),
                    "stars": int(meta.get("stargazers_count", 0)),
                    "forks": int(meta.get("forks_count", 0)),
                    "readme_excerpt": readme_text[:3500],
                    "tree": tree,
                    "source_mode": "live",
                }
        except (httpx.HTTPError, ValueError):
            pass

    for demo in DEMO_REPOS:
        if demo["full_name"].lower() == full_name.lower():
            return {
                "full_name": demo["full_name"],
                "description": demo["description"],
                "language": demo["language"],
                "stars": demo["stars"],
                "forks": demo["forks"],
                "readme_excerpt": demo["readme_excerpt"],
                "tree": demo.get("tree", []),
                "source_mode": "demo_fallback",
            }

    base = existing_repo or {}
    return {
        "full_name": base.get("full_name") or full_name,
        "description": base.get("description") or "",
        "language": base.get("language") or "",
        "stars": int(base.get("stars", 0)),
        "forks": int(base.get("forks", 0)),
        "readme_excerpt": base.get("readme_excerpt") or "",
        "tree": [],
        "source_mode": "cached",
    }
