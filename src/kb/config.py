"""src/kb/config.py
----------------------------------------
模块用途：运行配置模型与加载入口，聚合环境变量和默认值。
主要职责：
    1. 定义 Settings 字段与类型约束。
    2. 提供统一配置加载函数，供脚本与服务复用。
输入输出：输入：环境变量、可选 repoRoot。输出：Settings 实例。
边界约束：新增配置项需同步文档与 .env 示例。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, Field


class Settings(BaseModel):
    repoRoot: Path = Field(default_factory=lambda: Path.cwd())
    codexRunner: str = Field(default_factory=lambda: os.getenv("CODEX_RUNNER", "mock"))
    codexCommand: str | None = Field(default_factory=lambda: os.getenv("CODEX_COMMAND"))


def loadSettings(repoRoot: Path | None = None) -> Settings:
    if repoRoot is None:
        repoRoot = Path.cwd()
    return Settings(repoRoot=repoRoot)
