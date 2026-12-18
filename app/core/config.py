"""Application settings loaded from environment variables and optional .env file."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from functools import lru_cache


def _load_dotenv(path: str = ".env") -> None:
    if not os.path.isfile(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                key = k.strip()
                val = v.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = val
    except OSError:
        pass


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str
    db_path: str
    secret_key: str
    token_ttl_seconds: int
    demo_mode: bool
    github_token: str
    llm_api_key: str
    llm_base_url: str
    llm_model: str
    trending_ttl_seconds: int = 1800


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    _load_dotenv()
    secret = os.environ.get("TRENDLENS_SECRET_KEY", "").strip()
    if not secret:
        secret = secrets.token_hex(32)
    return Settings(
        app_name="TrendLens",
        db_path=os.environ.get("TRENDLENS_DB_PATH", "./data/trendlens.db").strip() or "./data/trendlens.db",
        secret_key=secret,
        token_ttl_seconds=int(os.environ.get("TRENDLENS_TOKEN_TTL", str(86400 * 7))),
        demo_mode=_env_bool("TRENDLENS_DEMO_MODE", False),
        github_token=os.environ.get("GITHUB_TOKEN", "").strip(),
        llm_api_key=(os.environ.get("TRENDLENS_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip(),
        llm_base_url=(
            os.environ.get("TRENDLENS_LLM_BASE_URL")
            or os.environ.get("OPENAI_BASE_URL")
            or "https://api.openai.com/v1"
        ).strip().rstrip("/"),
        llm_model=(os.environ.get("TRENDLENS_LLM_MODEL") or os.environ.get("OPENAI_MODEL") or "gpt-4o-mini").strip(),
    )
