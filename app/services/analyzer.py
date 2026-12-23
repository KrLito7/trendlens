"""Repository 4-dimension architecture analyzer (OpenAI-compatible LLM + rule fallback)."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

import httpx

from ..core.config import Settings
from .github_sync import classify_repo


def _extract_headings(readme: str) -> List[str]:
    out = []
    for line in (readme or "").splitlines():
        m = re.match(r"^#{1,3}\s+(.+)$", line.strip())
        if m:
            out.append(m.group(1).strip())
    return out[:10]


def _extract_bullets(readme: str) -> List[str]:
    out = []
    for line in (readme or "").splitlines():
        s = line.strip()
        if s.startswith(("- ", "* ")) and len(s) > 6:
            out.append(s[2:].strip())
    return out[:8]


_NEGATION_PREFIX_RE = re.compile(
    r"(?:\b(?:no|not|without|don't|doesn't|avoid|avoids|avoiding|instead\s+of|migrated\s+off|moved\s+off|replaced|replacing|drop|dropped|zero)\b"
    r"|无需|不依赖|不使用|不需要|不再使用|替代|摒弃|去掉|移除了?)"
    r"[\s,，:：\"'`]*$",
    re.I,
)
_CLAUSE_BREAK_RE = re.compile(r"[.!?;\n。！？；]")


def _readme_has_positive_signal(readme_low: str, needle: str) -> bool:
    """Return True when ``needle`` appears in README without a close negation prefix."""
    pat = re.escape(needle)
    if needle and needle[0].isalnum():
        pat = r"(?<![a-z0-9_])" + pat
    if needle and needle[-1].isalnum():
        pat = pat + r"(?![a-z0-9_])"
    for match in re.finditer(pat, readme_low):
        idx = match.start()
        window_start = max(0, idx - 28)
        prefix = readme_low[window_start:idx]
        # Only inspect the current clause so a prior sentence cannot negate this one.
        breaks = list(_CLAUSE_BREAK_RE.finditer(prefix))
        if breaks:
            prefix = prefix[breaks[-1].end():]
        if not _NEGATION_PREFIX_RE.search(prefix):
            return True
    return False


def _infer_stack(ctx: Dict[str, Any]) -> List[str]:
    stack: List[str] = []
    lang = (ctx.get("language") or "").strip()
    if lang:
        stack.append(lang)
    tree_str = " ".join(ctx.get("tree") or []).lower()
    readme_low = (ctx.get("readme_excerpt") or "").lower()
    signals = (
        ("FastAPI", ("fastapi",)),
        ("Playwright", ("playwright",)),
        ("Docker", ("dockerfile", "docker-compose")),
        ("PyTorch / CUDA", ("pytorch", "cuda", "torch")),
        ("React / TypeScript", ("package.json", "tsconfig", "react", "svelte")),
        ("Rust / Cargo", ("cargo.toml",)),
        ("CMake / C++", ("cmakelists.txt",)),
        ("SQLite", ("sqlite",)),
        ("Automated Tests", ("tests/", "pytest", "unittest")),
    )
    readme_needles = {
        "Docker": ("dockerfile", "docker-compose", "docker"),
    }
    for label, needles in signals:
        in_tree = any(n in tree_str for n in needles)
        in_readme = any(
            _readme_has_positive_signal(readme_low, n)
            for n in readme_needles.get(label, needles)
        )
        if (in_tree or in_readme) and label not in stack:
            stack.append(label)
    return stack[:6]


def rule_based_analysis(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic structural breakdown extracted from repository metadata and README."""
    full_name = ctx.get("full_name") or ""
    desc = (ctx.get("description") or "").strip()
    readme = (ctx.get("readme_excerpt") or "").strip()
    tree = ctx.get("tree") or []
    cat = classify_repo(full_name, desc, ctx.get("language") or "")
    stack = _infer_stack(ctx)
    headings = _extract_headings(readme)
    bullets = _extract_bullets(readme)

    what = desc or (bullets[0] if bullets else f"{full_name} 是一个 {ctx.get('language') or '多语言'} 开源项目。")

    arch_parts = []
    if tree:
        arch_parts.append(f"顶层结构包含：{', '.join(tree[:6])}")
    if headings:
        arch_parts.append(f"README 核心章节覆盖：{' / '.join(headings[:5])}")
    if bullets:
        arch_parts.append("关键模块信号：" + "；".join(bullets[:2]))
    architecture = "。".join(arch_parts) + "。" if arch_parts else f"归类为 {cat} 方向，主要基于 {ctx.get('language') or '脚本'} 构建。"

    tradeoffs = (
        f"同类 {cat} 仓库通常在「通用扩展性 vs 启动速度/依赖体量」间做取舍；"
        + (f"该项目包含容器化/构建配置（{', '.join(x for x in tree if 'docker' in x.lower() or 'toml' in x.lower() or 'cmake' in x.lower()) or '标准包配置'}），" if tree else "")
        + "精读时可重点对比它的依赖深度、插件边界与错误处理路径。"
    )

    entry_points = [
        f"本地 clone 后先跑通 README 最小示例与 tests/（如有），确认 {ctx.get('language') or '主'} 环境边界",
        f"围绕 {cat} 场景寻找尚未覆盖的边缘格式、限流降级或可观测性监控指标作为二次开发切口",
    ]

    return {
        "what_it_does": what,
        "architecture": architecture,
        "tradeoffs": tradeoffs,
        "entry_points": entry_points,
        "tech_stack": stack,
        "category": cat,
        "mode": "rule-based",
        "model": "deterministic",
    }


def _extract_first_json_object(raw: str) -> Optional[Dict[str, Any]]:
    """Parse the first valid JSON object, tolerating fences and stray prose braces."""
    text = (raw or "").strip()
    if not text:
        return None
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fence:
        try:
            obj = json.loads(fence.group(1))
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    decoder = json.JSONDecoder()
    pos = 0
    while True:
        idx = text.find("{", pos)
        if idx < 0:
            return None
        try:
            obj, _end = decoder.raw_decode(text, idx)
        except ValueError:
            pos = idx + 1
            continue
        if isinstance(obj, dict):
            return obj
        pos = idx + 1


def _clean_str_list(raw: Any, limit: int) -> List[str]:
    items = raw if isinstance(raw, list) else ([raw] if raw else [])
    out: List[str] = []
    for item in items:
        s = str(item or "").strip()
        if s:
            out.append(s)
        if len(out) >= limit:
            break
    return out


def _parse_llm_json(raw: str) -> Optional[Dict[str, Any]]:
    data = _extract_first_json_object(raw)
    if not data:
        return None
    what = str(data.get("what_it_does") or "").strip()
    architecture = str(data.get("architecture") or "").strip()
    tradeoffs = str(data.get("tradeoffs") or "").strip()
    entries = _clean_str_list(data.get("entry_points"), 4)
    if not (what and architecture and tradeoffs and entries):
        return None
    stack = _clean_str_list(data.get("tech_stack"), 6)
    return {
        "what_it_does": what,
        "architecture": architecture,
        "tradeoffs": tradeoffs,
        "entry_points": entries,
        "tech_stack": stack,
    }


def analyze_repository(
    ctx: Dict[str, Any],
    settings: Settings,
    client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    """Analyze a repository using an OpenAI-compatible LLM when configured, else rules."""
    if not settings.llm_api_key:
        return rule_based_analysis(ctx)

    prompt_payload = {
        "full_name": ctx.get("full_name"),
        "description": ctx.get("description"),
        "language": ctx.get("language"),
        "tree": (ctx.get("tree") or [])[:20],
        "readme_excerpt": (ctx.get("readme_excerpt") or "")[:2400],
    }
    messages = [
        {
            "role": "system",
            "content": (
                "你是资深软件架构师，帮开发者精读开源仓库。请基于输入材料输出严格 JSON："
                '{"what_it_does":"一句话说明核心功能",'
                '"architecture":"核心模块与数据流架构",'
                '"tradeoffs":"技术选型取舍与适用边界",'
                '"entry_points":["二次开发或贡献 PR 的切入点 1","切入点 2"],'
                '"tech_stack":["主要技术栈标签"]}。'
                "不要编造输入中没有体现的模块名。"
            ),
        },
        {"role": "user", "content": json.dumps(prompt_payload, ensure_ascii=False)},
    ]
    url = f"{settings.llm_base_url}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.llm_api_key}",
    }
    body = {"model": settings.llm_model, "messages": messages, "temperature": 0.2, "max_tokens": 500}

    try:
        if client is not None:
            resp = client.post(url, headers=headers, json=body, timeout=20.0)
        else:
            resp = httpx.post(url, headers=headers, json=body, timeout=20.0)
        if resp.status_code == 200:
            data = resp.json()
            content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
            parsed = _parse_llm_json(content)
            if parsed:
                fallback = rule_based_analysis(ctx)
                parsed["category"] = fallback["category"]
                if not parsed["tech_stack"]:
                    parsed["tech_stack"] = fallback["tech_stack"]
                parsed["mode"] = "llm"
                parsed["model"] = settings.llm_model
                return parsed
    except (httpx.HTTPError, ValueError, KeyError, IndexError):
        pass

    return rule_based_analysis(ctx)
