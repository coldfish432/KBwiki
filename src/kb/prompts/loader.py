"""src/kb/prompts/loader.py
----------------------------------------
模块用途：项目业务实现模块。
主要职责：
    1. 承载当前子系统的核心逻辑与可复用函数。
    2. 为脚本层或服务层提供稳定调用接口。
输入输出：输入：函数参数、配置或文件上下文。输出：结构化结果或受控文件写入。
边界约束：优先保证可追踪与可回滚，避免隐式副作用。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PROMPTS_DIR = ROOT / "prompts"


def renderPrompt(name: str, values: dict[str, str]) -> str:
    promptPath = PROMPTS_DIR / name
    if not promptPath.exists():
        raise FileNotFoundError(f"Prompt file not found: {promptPath.as_posix()}")
    template = promptPath.read_text(encoding="utf-8")
    return template.format(**values)

