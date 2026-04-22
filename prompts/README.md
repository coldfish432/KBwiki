# Prompt 维护说明

本目录用于集中维护项目提示词模板，避免把提示词硬编码在 Python 代码中。

## 当前模板

- `codex_task_prompt.md`：`LocalCodexRunner` 执行任务时发送给 Codex CLI 的主提示词。

## 渲染方式

- 加载入口：`src/kb/prompts/loader.py`
- 调用方式：`renderPrompt(name, values)`
- 模板变量使用 Python `str.format` 语法，如 `{taskId}`、`{constraints}`。

## 维护原则

- 仅在此目录修改提示词文案。
- 代码中只保留变量拼装与调用，不再内联大段提示词文本。
