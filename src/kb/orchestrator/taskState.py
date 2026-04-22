"""
src/kb/orchestrator/taskState.py
-----------------------------------------
任务状态文件迁移工具。

模块用途：
    1. 在 `pending/running/completed/failed` 目录间迁移任务文件。
    2. 保证任务记录里的 `taskPath` 与实际文件位置一致。
    3. 使用原子写入/替换降低中断导致的半写入风险。
"""

from __future__ import annotations

from pathlib import Path

from kb.models import TaskRecord
from kb.paths import KBPaths
from kb.tasks.taskWriter import renderTask, writeTask
from kb.utils.files import atomicWrite, replaceFile


def moveTask(paths: KBPaths, task: TaskRecord, status: str) -> Path:
    """迁移任务到目标状态目录并返回新任务文件路径。

    Args:
        paths: 仓库路径对象。
        task: 需要迁移的任务记录。
        status: 目标状态（`pending` / `running` / `completed` / `failed`）。

    Returns:
        目标任务文件绝对路径。

    处理分支：
        - 同路径更新：只重写内容，不做目录迁移。
        - 跨目录迁移：先把新内容写到原文件，再原子替换到目标路径。
        - 首次落盘：调用 `writeTask` 创建目标状态文件。
    """
    currentPath = Path(task.taskPath) if task.taskPath else None
    folder = {
        "pending": paths.taskPending,
        "running": paths.taskRunning,
        "completed": paths.taskCompleted,
        "failed": paths.taskFailed,
    }[status]
    targetPath = folder / f"{task.taskId}.md"
    task.taskPath = targetPath.as_posix()
    task.status = status

    if currentPath and currentPath.exists():
        try:
            samePath = currentPath.resolve() == targetPath.resolve()
        except FileNotFoundError:
            samePath = False
        if samePath:
            atomicWrite(targetPath, renderTask(task))
            return targetPath
        atomicWrite(currentPath, renderTask(task))
        targetPath.parent.mkdir(parents=True, exist_ok=True)
        replaceFile(currentPath, targetPath)
        return targetPath

    return writeTask(paths, task, status=status)
