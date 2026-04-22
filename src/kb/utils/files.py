"""src/kb/utils/files.py
----------------------------------------
模块用途：项目业务实现模块。
主要职责：
    1. 承载当前子系统的核心逻辑与可复用函数。
    2. 为脚本层或服务层提供稳定调用接口。
输入输出：输入：函数参数、配置或文件上下文。输出：结构化结果或受控文件写入。
边界约束：优先保证可追踪与可回滚，避免隐式副作用。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

WINDOWS_REPLACE_RETRY_ERRORS = {5, 32}


def _withReplaceRetry(operation: Callable[[], None], attempts: int = 20, delaySeconds: float = 0.05) -> None:
    lastError: OSError | None = None
    for attempt in range(attempts):
        try:
            operation()
            return
        except PermissionError as exc:
            lastError = exc
            if attempt == attempts - 1:
                raise
            time.sleep(delaySeconds)
        except OSError as exc:
            lastError = exc
            if getattr(exc, "winerror", None) not in WINDOWS_REPLACE_RETRY_ERRORS or attempt == attempts - 1:
                raise
            time.sleep(delaySeconds)
    if lastError is not None:
        raise lastError


def replaceFile(source: Path, target: Path) -> None:
    _withReplaceRetry(lambda: source.replace(target))


def atomicWrite(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    replaceFile(tmp, path)
