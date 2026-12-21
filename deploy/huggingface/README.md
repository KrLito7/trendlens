---
title: TrendLens
emoji: 📊
colorFrom: slate
colorTo: blue
sdk: docker
app_port: 7860
license: mit
short_description: GitHub Trending AI Radar & Repository Architecture Analyzer
---

# TrendLens (Live Demo)

GitHub Trending AI 架构雷达与项目精读全栈工作台（FastAPI + SQLite + SSE + Zero-CDN Vanilla SPA）。

- **Source Code**: [KrLito7/trendlens](https://github.com/KrLito7/trendlens)
- **Built by**: [KrLito7](https://github.com/KrLito7)

> Note: On free Hugging Face Spaces CPU tier, SQLite storage inside the container is ephemeral across Space rebuilds/sleep restarts. For persistent private notebooks or custom LLM analysis, clone the GitHub repo locally or pass `OPENAI_API_KEY` / `GITHUB_TOKEN` in Space Secrets.
