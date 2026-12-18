# TrendLens

**GitHub Trending AI 架构雷达与项目精读工作台**

把每日 GitHub 开源热门榜自动聚合成可检索、可追踪、可沉淀学习笔记的工程化工作台：支持榜单同步与自动分类、自定义仓库一键异步拆解、**SSE 实时流推送进度**、可选兼容 OpenAI 协议的 4 维架构分析（未配置 Key 时自动走确定性规则引擎），以及多用户隔离的精读收藏与 Markdown 笔记库。

## 核心架构

- **后端 API**：FastAPI + Pydantic v2 + SQLite（WAL 模式 + 参数化 SQL + 外键级联）
- **实时任务流**：后台线程调度 + `StreamingResponse` (`text/event-stream`) SSE 进度推流
- **鉴权与隔离**：`PBKDF2-HMAC-SHA256` 密码哈希 + `HMAC-SHA256` 无状态签名 Token，收藏与笔记严格校验 `user_id` 归属
- **分析引擎**：支持任意 OpenAI-compatible `/chat/completions` 接口，也内置无需外网 Key 即可产出结构化 4 维报告的规则兜底引擎
- **前端 SPA**：零外部 CDN 依赖的原生 HTML / CSS / JavaScript 双主题工作台（深/浅色切换、滑出式 SSE 拆解抽屉、响应式移动端适配）

## 快速启动（本地开发）

```powershell
# 1. 创建并激活虚拟环境（如已创建可跳过前两步）
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. 复制环境变量模板（可选：默认开启演示数据池并自动生成会话密钥）
copy .env.example .env

# 3. 启动 FastAPI 服务
uvicorn app.main:app --reload --port 8000
```

打开浏览器访问 `http://127.0.0.1:8000`，Swagger 接口文档位于 `http://127.0.0.1:8000/docs`。

## 环境变量说明（`.env.example`）

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `TRENDLENS_DB_PATH` | `data/trendlens.db` | SQLite 数据库文件路径 |
| `TRENDLENS_SECRET_KEY` | 运行时随机生成 | Token 签名密钥，生产部署请固定高熵随机串 |
| `TRENDLENS_DEMO_MODE` | `true` | 为 `true` 时使用内置精选开源仓库池，无需外网即可体验完整流程；设为 `false` 将实时抓取 GitHub Trending |
| `GITHUB_TOKEN` | 空 | 可选，用于提高拉取任意仓库元信息与 README 时的 GitHub API 限额 |
| `OPENAI_API_KEY` | 空 | 可选，配置后启用 LLM 四维架构拆解；留空自动使用规则引擎 |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | 任意 OpenAI 兼容网关地址 |
| `OPENAI_MODEL` | `gpt-4o-mini` | 分析模型名称 |

## API 概览

- `GET /api/health`：健康检查与当前运行模式
- `POST /api/auth/register` / `POST /api/auth/login` / `GET /api/auth/me`：注册、登录与当前身份校验
- `GET /api/trending` / `POST /api/trending/sync`：按方向分类、语言、关键词筛选并同步趋势仓库
- `POST /api/repos/analyze` / `POST /api/repos/{owner}/{name}/analyze`：触发异步仓库拆解任务（HTTP 202）
- `GET /api/jobs/{job_id}` / `GET /api/jobs/{job_id}/events`：查询任务状态与 SSE 实时进度流
- `GET/POST /api/watchlist`、`PATCH/DELETE /api/watchlist/{item_id}`：个人精读库管理
- `GET/POST /api/watchlist/{item_id}/notes`、`PATCH/DELETE /api/notes/{note_id}`：精读 Markdown 笔记 CRUD

## Docker 部署模板

> 注：本项目随附 `Dockerfile` 与 `docker-compose.yml` 模板供容器环境构建部署。

```bash
# 使用 Compose 启动（持久化 SQLite 至命名卷 trendlens_data）
TRENDLENS_SECRET_KEY="replace-with-strong-secret" docker compose up -d --build
```

## 运行测试

```powershell
pytest -v
```
