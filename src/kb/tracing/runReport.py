"""src/kb/tracing/runReport.py
----------------------------------------
模块用途：运行追踪与差异报告层，用于审计与回溯。
主要职责：
    1. 采集本轮变更清单、来源链路与摘要。
    2. 输出可读报告或结构化追踪数据。
输入输出：输入：执行前后快照、变更集。输出：报告文件与统计结果。
边界约束：追踪结果应可复现，禁止依赖不稳定随机顺序。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path

from kb.models import TaskRecord
from kb.paths import KBPaths
from kb.utils.files import atomicWrite
from kb.utils.timestamps import utcNowIso


def buildRunReport(task: TaskRecord, validationErrors: list[str]) -> str:
    lines = [
        "# Run Report",
        "",
        f"- taskId: {task.taskId}",
        f"- taskType: {task.taskType}",
        f"- sourceSlug: {task.sourceSlug}",
        f"- rawPath: {task.rawPath}",
        f"- createdAt: {task.createdAt}",
        f"- startedAt: {task.startedAt or ''}",
        f"- finishedAt: {task.finishedAt or ''}",
        f"- status: {task.status}",
        f"- reportGeneratedAt: {utcNowIso()}",
        "",
        "## Changed Files",
    ]
    lines.extend(f"- {item}" for item in task.changedFiles or ["(none)"])
    lines.extend(["", "## Validation"])
    if validationErrors:
        lines.extend(f"- FAIL: {item}" for item in validationErrors)
    else:
        lines.append("- PASS")
    if task.errorMessage:
        lines.extend(["", "## Error", task.errorMessage])
    return "\n".join(lines).rstrip() + "\n"


def writeRunReport(paths: KBPaths, task: TaskRecord, validationErrors: list[str]) -> Path:
    safeTimestamp = (task.startedAt or task.createdAt).replace(":", "-")
    folder = paths.outputIngest / task.sourceSlug / safeTimestamp
    folder.mkdir(parents=True, exist_ok=True)
    reportPath = folder / "run-report.md"
    atomicWrite(reportPath, buildRunReport(task, validationErrors))
    task.reportPath = reportPath.as_posix()
    return reportPath
