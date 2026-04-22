"""src/kb/tasks/taskWriter.py
----------------------------------------
模块用途：任务文件模型与读写层，实现 pending/running/completed 流转。
主要职责：
    1. 定义任务数据结构与序列化规则。
    2. 提供任务文件加载、写入与状态迁移能力。
输入输出：输入：任务 markdown/json 文本。输出：任务模型或状态文件。
边界约束：写入需原子化并保留可追踪字段（时间戳、状态、来源）。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path

from kb.models import TaskRecord
from kb.paths import KBPaths
from kb.utils.files import atomicWrite
from kb.utils.markdown import dumpFrontmatter


def renderTask(task: TaskRecord) -> str:
    metadata = task.model_dump()
    lines = [
        "# Task: ingest source into wiki" if task.taskType == "ingest" else "# Task: restructure knowledge wiki" if task.taskType == "restructure" else f"# Task: {task.taskType}",
        "",
        "## Task Type",
        task.taskType.capitalize(),
        "",
        "## Source",
        f"- raw path: {task.rawPath}",
        f"- source slug: {task.sourceSlug}",
        f"- domain: {task.domain}",
        "",
        "## Goal",
        task.goal,
        "",
        "## Allowed Read Paths",
        *[f"- {item}" for item in task.allowedReadPaths],
        "",
        "## Allowed Write Paths",
        *[f"- {item}" for item in task.allowedWritePaths],
        "",
        "## Required Outputs",
        *[f"{index}. {item}" for index, item in enumerate(task.requiredOutputs, start=1)],
        "",
        "## Constraints",
        *[f"- {item}" for item in task.constraints],
        "",
        "## Done Definition",
        *[f"- {item}" for item in task.doneDefinition],
        "",
    ]
    return f"{dumpFrontmatter(metadata)}\n" + "\n".join(lines).rstrip() + "\n"


def writeTask(paths: KBPaths, task: TaskRecord, status: str = "pending") -> Path:
    folder = {
        "pending": paths.taskPending,
        "running": paths.taskRunning,
        "completed": paths.taskCompleted,
        "failed": paths.taskFailed,
    }[status]
    path = folder / f"{task.taskId}.md"
    task.taskPath = path.as_posix()
    task.status = status
    atomicWrite(path, renderTask(task))
    return path
