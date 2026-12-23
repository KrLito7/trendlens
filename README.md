# TrendLens

**GitHub Trending AI 架构雷达与项目精读全栈工作台**

*Turn daily GitHub Trending repositories into structured 4-dimension architecture briefs, live SSE job streams, and user-isolated Markdown study notes.*

[![Live Full-Stack](https://img.shields.io/badge/Full--Stack-Render%20Live-46e3b7?logo=render&logoColor=000)](https://trendlens-i0qb.onrender.com/)
[![Live Demo](https://img.shields.io/badge/Static%20Demo-GitHub%20Pages-0969da)](https://krlito7.github.io/trendlens/)
[![HF Space](https://img.shields.io/badge/HF%20Space-TrendLens-ffd21e?logo=huggingface&logoColor=000)](https://huggingface.co/spaces/Kirito0918/trendlens)
[![CI](https://github.com/KrLito7/trendlens/actions/workflows/ci.yml/badge.svg)](https://github.com/KrLito7/trendlens/actions/workflows/ci.yml)
![Python 3.11 / 3.13](https://img.shields.io/badge/Python-3.11%20%7C%203.13-2f81f7)
![FastAPI + SQLite](https://img.shields.io/badge/Stack-FastAPI%20%2B%20SQLite%20%2B%20SSE-1d6b4e)
[![License: MIT](https://img.shields.io/badge/License-MIT-585752)](LICENSE)

> **公网在线入口**：[**Render 全栈完整版（实时抓榜 + SSE + 登录笔记）→**](https://trendlens-i0qb.onrender.com/) ｜ [**GitHub Pages 零冷启动体验 →**](https://krlito7.github.io/trendlens/) ｜ [**Hugging Face Space →**](https://huggingface.co/spaces/Kirito0918/trendlens)
> <sub>**双栈部署互补**：Render 入口由本仓 [`Dockerfile`](Dockerfile) 直接构建运行完整后端（实测实时抓取 GitHub Trending、SSE 异步拆解与用户笔记；Free 档闲置 15 分钟休眠、唤醒约 50s）。GitHub Pages / HF Space 为 `tools/build_static.py` 导出的零冷启动静态交互版（浏览器直连 GitHub API + `localStorage` 持久化）。</sub>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/preview-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/preview-light.png" />
    <img alt="TrendLens Master-Detail Architecture Workbench" src="docs/preview-light.png" width="100%" />
  </picture>
</p>

---

## 为什么做 TrendLens（Overview）

刷 GitHub Trending 时，最花时间的不是“找不到热门项目”，而是每次都要点进十几个仓库、翻 README 才能判断：**它解决了什么问题、架构边界在哪、值不值得跟读甚至二开提 PR？**

**TrendLens** 把这一套研究流程做成了本地与团队都可运行的全栈工作台：

1. **趋势聚类雷达**：抓取 GitHub Trending（并内置离线演示池），按 `Agent / Workflow`、`Inference / Local AI`、`AI Frontend / UI`、`DevTools / CLI` 分类筛选。
2. **SSE 实时四维拆解**：支持榜单项目与任意自定义 `owner/repo` / GitHub URL，后台异步拉取元数据与 README，通过 **Server-Sent Events (`EventSource`)** 实时流式推送进度，生成「核心定位 / 系统架构 / 技术选型取舍 / 二开与 PR 切入点」四维报告；配置 `OPENAI_API_KEY` 后启用大模型解析，留空则自动使用内置规则结构引擎。
3. **多用户隔离的精读笔记库**：`PBKDF2-HMAC-SHA256` 密码哈希 + `HMAC-SHA256` Bearer Token 鉴权，支持将项目标为 `待精读 / 精读中 / 已吃透`，并在右侧工作台直接管理按 `user_id` 严格隔离的 Markdown 学习笔记。

> **English Quick Summary:** TrendLens is a lightweight full-stack GitHub Trending radar & codebase reader built with **FastAPI**, **Pydantic v2**, **SQLite (WAL)**, and a zero-CDN **vanilla HTML/CSS/JS** master-detail UI. It supports async repository breakdown over **SSE**, optional OpenAI-compatible LLM analysis (with deterministic rule fallback), and per-user isolated Markdown notes.

---

## 界面演进：从 AI 模板到精工控制台

初版界面使用了常见的紫蓝渐变按钮、背景光晕和圆角卡片墙；随后结合 [`taste-skill` (`design-taste-frontend` 2.6)](https://github.com/Leonxlnx/taste-skill) 与无头浏览器审计，重构为 **高密度主从控制台**（顶部方向聚类与语言占比分布条、GitHub Linguist 语言色点、今日 Star 动量微条、左右等高独立滚动双栏 + 预置四维简报与 README 结构预览，并支持深浅双主题与移动端单列切换，通过 `look.mjs` 5 视口 `findings: []` 零问题验收）：

<table>
  <tr>
    <th width="50%">重构前：常见 AI 卡片模板风</th>
    <th width="50%">重构后：精工双栏雷达控制台</th>
  </tr>
  <tr>
    <td><img src="docs/preview-before-ai.png" alt="Before UI: AI gradient cards" /></td>
    <td><img src="docs/preview-dark.png" alt="After UI: Linear-inspired master-detail radar console" /></td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <sub>顶部趋势分布条 + 左栏动量榜单 + 右栏预置四维简报、README 摘要与内联 SSE 进度；390px / 320px 移动端自动切换列表与详情视图，横向零溢出。</sub>
    </td>
  </tr>
</table>

<details>
<summary>查看移动端实拍（390px 列表视图）与深色主题</summary>

<table>
  <tr>
    <td width="68%"><img src="docs/preview-dark.png" alt="Dark theme workspace" /></td>
    <td width="32%"><img src="docs/preview-mobile.png" alt="Mobile 390px radar list" /></td>
  </tr>
</table>

</details>

---

## 技术架构与目录结构

- **后端 API**：FastAPI + Pydantic v2 + SQLite（WAL 模式 + 外键级联 + 参数化 SQL）
- **异步任务与流**：后台线程任务调度 + `StreamingResponse` (`text/event-stream`) SSE 进度推流
- **鉴权与数据隔离**：`PBKDF2-HMAC-SHA256` + `HMAC-SHA256` 无状态签名 Token，收藏与笔记接口均做 `user_id` 归属检查
- **前端 SPA**：零 CDN 依赖的原生 HTML / CSS / JavaScript（动态内容全量 `esc()` 转义防 XSS + 离线 `Figtree` 字体）

```text
trendlens/
├── app/
│   ├── api/            # auth, trending, repos, jobs (SSE), watchlist & notes 路由
│   ├── core/           # 环境变量配置与密码/Token 安全工具
│   ├── db/             # SQLite WAL 建表与参数化 Repository CRUD
│   ├── services/       # GitHub Trending 抓取解析、4 维分析引擎、SSE JobRunner
│   ├── static/         # Switchboard + Directory 双主题 SPA、离线 Figtree 与静态桥接
│   └── main.py         # FastAPI 应用工厂与生命周期初始化
├── tools/              # build_static.py（导出零后端静态交互产物 dist/）
├── deploy/huggingface/ # Hugging Face Space 部署配置与同步脚本
├── tests/              # 29 项 pytest（14 项集成与越权隔离测试 + 15 项四维拆解离线评测）
├── docs/               # README 实机截图与四维评测指南（analyzer-eval-guide.md）
├── .github/workflows/  # CI（Python 3.11 / 3.13）与 GitHub Pages 自动部署
├── Dockerfile
├── docker-compose.yml
└── render.yaml
```

---

## 快速启动（本地开发）

```powershell
# 1. 创建并激活虚拟环境
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. 复制环境变量模板（可选：留空将使用本地内置会话密钥与规则分析引擎）
copy .env.example .env

# 3. 启动 FastAPI 服务
uvicorn app.main:app --reload --port 8000
```

打开浏览器访问 `http://127.0.0.1:8000/`（Swagger 接口文档位于 `http://127.0.0.1:8000/docs`）。

### 环境变量说明（[`.env.example`](.env.example)）

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `TRENDLENS_DB_PATH` | `data/trendlens.db` | SQLite 数据库路径 |
| `TRENDLENS_SECRET_KEY` | 运行时随机生成 | Token 签名密钥，生产部署请固定高熵随机串 |
| `TRENDLENS_DEMO_MODE` | `false` | 设为 `true` 时使用内置精选开源样本池离线体验；为 `false` 时优先抓取在线 GitHub Trending（异常时安全回退样本池） |
| `GITHUB_TOKEN` | 空 | 可选，提高拉取任意仓库元数据与 README 的 GitHub API 限额 |
| `OPENAI_API_KEY` | 空 | 可选，配置后开启大模型四维架构拆解；留空自动走确定性规则引擎 |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | 任意 OpenAI 兼容网关地址 |
| `OPENAI_MODEL` | `gpt-4o-mini` | 分析模型名称 |

---

## API 概览

- `GET /api/health`：健康检查、当前抓取模式与规则/LLM 状态
- `POST /api/auth/register` / `POST /api/auth/login` / `GET /api/auth/me`：注册、登录与身份验证
- `GET /api/trending` / `POST /api/trending/sync`：按分类、语言、关键词过滤并同步趋势仓库
- `POST /api/repos/analyze` / `POST /api/repos/{owner}/{name}/analyze`：触发异步拆解任务（返回 HTTP `202` 与 `job`）
- `GET /api/jobs/{job_id}` / `GET /api/jobs/{job_id}/events`：查询任务快照与实时 SSE 事件流
- `GET/POST /api/watchlist`、`PATCH/DELETE /api/watchlist/{item_id}`：个人精读库管理
- `GET/POST /api/watchlist/{item_id}/notes`、`PATCH/DELETE /api/notes/{note_id}`：精读 Markdown 笔记 CRUD

---

## 在线体验与部署（Render / GitHub Pages / HF Space / Docker）

### 公网全栈容器版（Render，已上线）

- **在线地址**：[`https://trendlens-i0qb.onrender.com/`](https://trendlens-i0qb.onrender.com/)（基于仓库根目录 [`Dockerfile`](Dockerfile) 构建的 Docker Web Service，Free 档）
- **实测表现**：`GET /api/health` 返回 `{"status":"ok","version":"0.1.0","demo_mode":false,"llm_configured":false,"repos":16}`，首次启动即自动抓取当日 GitHub Trending 榜单并启用完整 SSE 拆解与注册/笔记链路。
- **使用说明**：Free 档闲置 15 分钟休眠（唤醒冷启动约 50 秒），无免费持久卷时容器重启会重置 SQLite 数据；快速展示建议同时配合下方的零冷启动静态版。

### 在线静态交互版（GitHub Pages & Hugging Face Space，零冷启动）

- **GitHub Pages**：[`https://krlito7.github.io/trendlens/`](https://krlito7.github.io/trendlens/)（由 [`.github/workflows/pages.yml`](.github/workflows/pages.yml) 在每次推送后运行 `python tools/build_static.py --out dist` 自动部署）
- **Hugging Face Static Space**：[`https://huggingface.co/spaces/Kirito0918/trendlens`](https://huggingface.co/spaces/Kirito0918/trendlens)（可通过 [`deploy/huggingface/sync_space.ps1`](deploy/huggingface/sync_space.ps1) 生成并上传静态 Space 包）
- **能力边界**：静态版预置精选 AI 仓库四维简报、方向筛选与深浅主题切换，支持在浏览器端直连 GitHub 公开 API 实时拆解任意 `owner/repo` 并通过 `localStorage` 保存精读库与笔记；不依赖后端，零冷启动。

### 本地容器与云平台部署模板（FastAPI + SQLite + SSE）

```bash
# 本地容器启动模板（映射 8000 端口并持久化 SQLite 至命名卷 trendlens_data）
TRENDLENS_SECRET_KEY="replace-with-strong-secret" docker compose up -d --build
```

- **Render Blueprint / Web Service**：仓库根目录提供 [`render.yaml`](render.yaml) 模板，亦可在 Render Dashboard 通过 `New → Web Service` 选择 Docker Runtime 部署。
- **Docker 版 Space 清单（[`deploy/huggingface/README.md`](deploy/huggingface/README.md)）**：兼容 `UID 1000` 与 `${PORT}`，可用于有计算配额的 Docker Host / Space（当前 HF 免费个人账户仅开放 Static Space）。

- **已实测通过**：
  - `pytest -v` **29/29 全部通过**（含 14 项集成与越权隔离测试、OpenAI 兼容接口 Mock、HTML 解析，以及 [analyzer-eval-guide.md](docs/analyzer-eval-guide.md) 15 项四维拆解离线评测），GitHub Actions CI（Python 3.11 / 3.13）通过。
  - [`Dockerfile`](Dockerfile) 已在 Render 云端实际完成镜像构建与部署运行，公网访问 `https://trendlens-i0qb.onrender.com/` 与 `/api/health` 均返回 HTTP `200`。
  - 无头 Edge 实测深浅双主题、注册登录、内联 SSE 拆解、收藏笔记保存、静态产物 `dist/` 与桌面/移动端零横向溢出；通过 `design-taste-frontend` `look.mjs` 5 视口审计（`1440×900` / `1024×768` / `768×1024` / `390×844` / `320×720`，`findings: []`）；GitHub Pages 与 HF Static Space 公网访问均返回 HTTP `200`。
- **尚未在本机容器实跑**：本机已安装 Docker Desktop 4.103.0，但尚未完成 Windows WSL2 内核启用/更新，故本地 `docker compose up -d --build` 尚待 WSL2 就绪后补测（生产同源 [`Dockerfile`](Dockerfile) 已在 Render 云端构建通过）。

## 测试

```powershell
pytest -v
```
