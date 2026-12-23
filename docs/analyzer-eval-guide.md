# 四维架构拆解评测指南（Analyzer Evaluation Guide）

## 1. 目标与边界

`app/services/analyzer.py` 负责生成开源仓库的四维架构拆解（`what_it_does` / `architecture` / `tradeoffs` / `entry_points`），支持 OpenAI 兼容 LLM 与确定性规则兜底。本指南定义一套**离线、零成本、可复现**的四维质量评测标准。

- **验证范围**：结构完整性、JSON 解析与异常降级鲁棒性、技术栈精确率（防误报）、最小输入边界与向后兼容性。
- **非目标（诚实边界）**：离线 Mock 评测不替代真实在线 LLM 的语义幻觉抽检；后续若接入线上 Key，仍需抽样真实仓库做人工复核或 LLM-as-Judge。

## 2. 四维评分 Rubric

| 维度 | 验收标准 | 对应失败模式 |
| :--- | :--- | :--- |
| **D1. 结构完整性** | `what_it_does`、`architecture`、`tradeoffs` 去除首尾空白后均非空；`entry_points` 清洗空白后至少 1 条 | LLM 返回残缺 JSON（仅 `what_it_does` 非空）被误当作成功，导致前端出现空卡片 |
| **D2. 解析与降级鲁棒性** | 支持 `` ```json `` 代码块与无代码块混排外层 `{}` 注释；LLM 返回 HTTP `429` / `500` / 超时 / 畸形 JSON 时稳定回退 `mode="rule-based"` | 贪婪正则 `r"\{.*\}"` 跨对象吞入外层 `{}` 导致合法 JSON 解码失败 |
| **D3. 技术栈精确率（防误报）** | `tree` 文件信号为强信号；`readme_excerpt` 为弱信号，命中前 28 字符内存在否定表述（如 `no` / `without` / `not` / `migrated off` / `replaced` / `instead of` / `无需` / `不依赖` / `不使用`）时跳过 | README 写 `"without Docker"` 或 `"migrated off React"` 被误判进 `tech_stack` |
| **D4. 最小输入与真实样本回归** | `dist/demo-data.json` 全部 7 个仓库样本及全空最小仓库均输出完整 schema，不抛异常、不编造不存在的 `tree` 顶层目录 | 缺 `description` / `tree` / `readme_excerpt` 时字段缺失或表述异常 |

## 3. 执行与对照流程

1. 改造前先运行 `pytest tests/test_analyzer_eval.py -v` 记录失败基线；
2. 对照根因做最小改动修复 `app/services/analyzer.py`（保持返回 JSON schema 不变）；
3. 重跑 `pytest -v`，确认原有 14 项集成测试与新增 15 项 4 维评测（共 29 项）全绿。
