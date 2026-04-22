"""
src/kb/orchestrator/ingestOrchestrator.py
-----------------------------------------
知识库任务编排器（ingest / restructure）。

核心职责：
    1. 发现可导入的 raw 源文件并创建 pending 任务。
    2. 执行任务前后做快照、变更校验与状态迁移。
    3. 失败时统一回滚并落盘 failed 任务。
    4. 控制报告产出策略：restructure 仅写任务日志，不额外生成 run report。
"""

from __future__ import annotations

from pathlib import Path

from kb.models import TaskRecord
from kb.operations.ingest import classifyIngestDomain
from kb.paths import KBPaths
from kb.restructure import computeAndCacheClusterStats
from kb.tasks import buildIngestTask, buildRestructureTask, writeTask
from kb.tracing.runReport import writeRunReport
from kb.utils.slug import slugify
from kb.utils.timestamps import utcNowIso
from .changeValidator import validateTaskChanges
from .rollback import restoreSnapshot, snapshotFiles
from .taskRunner import CodexRunner
from .taskState import moveTask

SUPPORTED_SOURCE_SUFFIXES = {
    ".md",
    ".txt",
    ".pdf",
    ".docx",
    ".pptx",
    ".xlsx",
    ".xls",
    ".eml",
    ".html",
    ".htm",
    ".wav",
    ".mp3",
    ".m4a",
    ".mp4",
    ".flac",
    ".aiff",
    ".url",
}


class IngestOrchestrator:
    """任务编排器：负责流程控制，不直接承担页面生成细节。"""

    def __init__(self, repoRoot: Path, runner: CodexRunner) -> None:
        self.repoRoot = repoRoot
        self.paths = KBPaths(repoRoot)
        self.paths.ensure()
        self.runner = runner

    def detectNewSources(self) -> list[Path]:
        """扫描 raw 目录，返回尚未入库的候选源文件。

        判定规则：
            - 后缀在支持列表内。
            - stem->slug 对应的 source 页面不存在。
        """
        candidates: list[Path] = []
        for base in (self.paths.rawArticles, self.paths.rawNotes, self.paths.rawPapers):
            for path in sorted(base.glob("*")):
                if path.suffix.lower() not in SUPPORTED_SOURCE_SUFFIXES:
                    continue
                sourceSlug = slugify(path.stem)
                if self.paths.findSourcePage(sourceSlug) is None:
                    candidates.append(path)
        return candidates

    def createIngestTask(self, rawPath: Path) -> TaskRecord:
        """根据 raw 文件创建 ingest 任务并写入 pending。"""
        domain, _ = classifyIngestDomain(self.repoRoot, rawPath)
        task = buildIngestTask(rawPath.relative_to(self.repoRoot), domain=domain)
        writeTask(self.paths, task, status="pending")
        return task

    def createRestructureTask(self) -> TaskRecord:
        """创建 restructure 任务并绑定最新 cluster cache。"""
        cachePath = computeAndCacheClusterStats(self.repoRoot)
        task = buildRestructureTask(clusterCachePath=cachePath.relative_to(self.repoRoot).as_posix())
        writeTask(self.paths, task, status="pending")
        return task

    def runIngestTask(self, task: TaskRecord) -> TaskRecord:
        """兼容入口：执行 ingest 任务。"""
        return self.runTask(task)

    def runTask(self, task: TaskRecord) -> TaskRecord:
        """执行任务并完成状态迁移、校验与回滚。

        执行流程：
            1. 标记 running，记录 startedAt。
            2. 对 wiki 管理文件做快照。
            3. 调用 runner 执行。
            4. 校验 changedFiles 是否满足任务约束。
            5. 失败：回滚快照、标记 failed、可选写 run report。
            6. 成功：标记 completed、可选写 run report。
        """
        task.startedAt = utcNowIso()
        moveTask(self.paths, task, status="running")
        before = snapshotFiles(self.paths)
        result = self.runner.runTask(self.repoRoot, task)
        task.changedFiles = result.changedFiles
        validationErrors = validateTaskChanges(self.paths, task, result.changedFiles)
        if result.stdoutPath and task.taskType != "restructure":
            task.reportPath = result.stdoutPath

        if not result.success or validationErrors:
            restoreSnapshot(self.paths, before)
            task.status = "failed"
            task.finishedAt = utcNowIso()
            task.errorMessage = result.message or "; ".join(validationErrors)
            moveTask(self.paths, task, status="failed")
            if task.taskType != "restructure":
                writeRunReport(self.paths, task, validationErrors)
            return task

        task.status = "completed"
        task.finishedAt = utcNowIso()
        moveTask(self.paths, task, status="completed")
        if task.taskType != "restructure":
            writeRunReport(self.paths, task, validationErrors)
        return task
