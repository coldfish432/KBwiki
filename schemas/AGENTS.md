# 中文 Wiki Agent 规则

## 目标

Codex 负责在仓库内执行知识维护任务：读取 `raw/` 与 `wiki/`，在约束下更新知识页面、总览页与日志。

## 语言规则

- 所有新写入或更新的 wiki 正文默认使用简体中文。
- 即使输入是英文或其他语言，摘要、解释、分析与结论都应为中文。
- 专有名词、模型名、论文名、组织名、数据集名、source slug 可保留原文以保证可追溯。

## Obsidian 兼容

- 所有页面必须保持 Obsidian 兼容 Markdown。
- 内链使用真实页面路径（如 `[[agent/topics/指令微调]]`）。

## 读写边界

- 可读：`raw/`、`wiki/`、`schemas/AGENTS.md`、`schemas/page_schemas/`。
- 只能写入任务显式允许路径。
- 严禁修改 `raw/`。
- 严禁越权写入未授权目录。

## 核心文件

- `wiki/知识库总览.md`：全库主入口。
- `wiki/<domain>/<domain>领域总览.md`：领域主入口。
- `wiki/log.md`：事件流日志（append-only）。
- `tasks/*.md`：任务契约。

## 结构规则

- 不得创建或更新 `wiki/index.md`。
- 不得创建或更新 `wiki/<domain>/index.md`。
- 根入口与领域入口统一使用“总览”页面。

## ingest 规则

- 至少创建/更新一个 source 页：`wiki/<domain>/sources/<sourceSlug>.md`。
- source 页必须保留来源追踪信息。
- 创建或更新页面后，必须同步更新对应领域总览与根总览。
- 追加一条 `wiki/log.md` 事件。

## restructure 规则

- 目标：在不损失信息的前提下，优化领域边界与结构清晰度。
- 必须先读取本地簇缓存：`outputs/cache/cluster_stats.json`。
- 必须先给出候选簇清单（每簇至少包含：`pageCount`、`densityStd`、`topKeywords`、`crossClusterRatio`、`confidence`）。
- 仅允许对高置信度（high confidence）页面执行 merge/move。
- 中低置信度（medium/low confidence）页面保持不变。
- merge 必须保留可追溯信息（来源页面、关键内容、链接）。
- 结果事件流（merge/move/skip）只写入 `wiki/log.md`。
- restructure 不生成 run-report。

## 本地置信度定义

- 使用本地确定性评分，公式：`confidence = gate * base - riskPenalty`。
- `base = 0.45*densityStd + 0.30*stability + 0.20*sourceCoverage + 0.05*anchorConsistency`。
- `riskPenalty = 0.06*domainMixing + 0.05*isolation + 0.04*titleAnomaly`，并裁剪到 `[0, 0.15]`。
- 保护阈值：若 `densityStd >= 0.35` 且 `stability >= 0.75`，则 `riskPenalty *= 0.7`。
- 创建新主题/新领域必须同时满足：
  - `confidence >= 0.75`
  - `pageCount >= 8`
  - `densityStd >= 0.20`

## 安全规则

- 禁止伪造 source 中不存在的事实。
- 禁止无边界扩写与 source 无关内容。
- 禁止删除高价值信息；若需合并，必须确保无信息丢失。
- 禁止破坏既有有效 wiki 链接。
