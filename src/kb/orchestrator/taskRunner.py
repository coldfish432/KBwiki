"""
src/kb/orchestrator/taskRunner.py
-----------------------------------------
任务执行器抽象与执行实现。

执行模式：
    1. DryRunRunner：只走流程，不改文件。
    2. MockCodexRunner：本地确定性执行（不调用 Codex CLI），用于测试。
    3. LocalCodexRunner：调用 `codex exec` 执行真实任务。

本模块职责边界：
    - 负责“执行动作”与执行日志采集。
    - 不负责任务状态迁移（由 ingestOrchestrator 统一控制）。
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Protocol

from kb.config import loadSettings
from kb.models import TaskRecord, TaskRunResult
from kb.operations import ingestSource, restructureKnowledgeBase
from kb.paths import KBPaths
from kb.prompts import renderPrompt
from kb.tracing.diffReport import buildWikiSnapshot, collectChangedFiles


class CodexRunner(Protocol):
    """任务执行器协议：统一 `runTask` 调用形态。"""

    def runTask(self, repoRoot: Path, task: TaskRecord) -> TaskRunResult: ...


class DryRunRunner:
    """空执行 runner：验证编排链路，不产生任何落盘副作用。"""

    def runTask(self, repoRoot: Path, task: TaskRecord) -> TaskRunResult:
        return TaskRunResult(success=True, changedFiles=[], message="Dry run completed.")


class MockCodexRunner:
    """测试 runner：本地确定性执行，不依赖 Codex CLI。"""

    def runTask(self, repoRoot: Path, task: TaskRecord) -> TaskRunResult:
        """执行 mock 任务并输出文件差异。

        实现说明：
            1. 先记录 wiki 快照。
            2. 按任务类型调用本地业务入口（ingest / restructure）。
            3. 再做快照差分，作为 changedFiles 返回。
        """
        paths = KBPaths(repoRoot)
        before = buildWikiSnapshot(paths)
        if task.taskType == "restructure":
            restructureKnowledgeBase(repoRoot)
        else:
            ingestSource(repoRoot, repoRoot / task.rawPath, noLlm=True, domain=task.domain)
        after = buildWikiSnapshot(paths)
        message = (
            "Mock runner applied deterministic restructure."
            if task.taskType == "restructure"
            else "Mock runner applied deterministic ingest."
        )
        return TaskRunResult(success=True, changedFiles=collectChangedFiles(before, after), message=message)


def buildCodexPrompt(task: TaskRecord) -> str:
    """根据任务对象渲染 Codex prompt 模板。"""
    return renderPrompt(
        "codex_task_prompt.md",
        {
            "taskId": task.taskId,
            "taskType": task.taskType,
            "sourceSlug": task.sourceSlug,
            "rawPath": task.rawPath,
            "allowedReadPaths": "\n".join(f"- {item}" for item in task.allowedReadPaths),
            "allowedWritePaths": "\n".join(f"- {item}" for item in task.allowedWritePaths),
            "requiredOutputs": "\n".join(f"- {item}" for item in task.requiredOutputs),
            "constraints": "\n".join(f"- {item}" for item in task.constraints),
            "doneDefinition": "\n".join(f"- {item}" for item in task.doneDefinition),
        },
    )


class LocalCodexRunner:
    """真实执行 runner：调用 `codex exec` 处理任务。"""

    def __init__(self, command: list[str] | None = None) -> None:
        self.command = command

    def runTask(self, repoRoot: Path, task: TaskRecord) -> TaskRunResult:
        """执行单个任务并采集执行产物。

        流程：
            1. 校验 taskPath，准备输出日志目录。
            2. 记录执行前快照。
            3. 启动 codex 子进程，stdin 传入 prompt。
            4. 把 stdout/stderr 落盘到 outputs/logs。
            5. 记录执行后快照并计算 changedFiles。

        注意：
            - changedFiles 以本地文件快照差异为准，不信任模型自述。
            - 超时会返回 success=False 且不抛异常到上层。
        """
        if not task.taskPath:
            raise ValueError("Task path is required for local runner execution.")
        settings = loadSettings(repoRoot)
        paths = KBPaths(repoRoot)
        paths.outputLogs.mkdir(parents=True, exist_ok=True)
        before = buildWikiSnapshot(paths)
        try:
            process = subprocess.run(
                self._buildCommand(repoRoot, task, settings.codexCommand),
                cwd=repoRoot,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
                input=buildCodexPrompt(task),
                env=self._buildChildEnv(),
                timeout=self._taskTimeoutSeconds(),
            )
        except subprocess.TimeoutExpired:
            return TaskRunResult(
                success=False,
                changedFiles=[],
                message=f"Codex execution timed out after {self._taskTimeoutSeconds()} seconds.",
                stdoutPath=None,
                stderrPath=None,
            )
        stdoutPath = None
        stderrPath = None
        if process.stdout:
            stdoutFile = paths.outputLogs / f"{task.taskId}.stdout.log"
            stdoutFile.write_text(process.stdout, encoding="utf-8")
            stdoutPath = stdoutFile.as_posix()
        if process.stderr:
            stderrFile = paths.outputLogs / f"{task.taskId}.stderr.log"
            stderrFile.write_text(process.stderr, encoding="utf-8")
            stderrPath = stderrFile.as_posix()
        after = buildWikiSnapshot(paths)
        return TaskRunResult(
            success=process.returncode == 0,
            changedFiles=collectChangedFiles(before, after),
            stdoutPath=stdoutPath,
            stderrPath=stderrPath,
            message=process.stdout.strip() or process.stderr.strip(),
        )

    def _buildCommand(self, repoRoot: Path, task: TaskRecord, configuredCommand: str | None) -> list[str]:
        """构造 `codex exec` 命令行参数。"""
        if self.command:
            return self.command
        lastMessagePath = KBPaths(repoRoot).outputLogs / f"{task.taskId}.last-message.txt"
        base = shlex.split(configuredCommand) if configuredCommand else self._defaultCodexCommand()
        return [
            *base,
            "-C",
            str(repoRoot),
            "--skip-git-repo-check",
            "--sandbox",
            "workspace-write",
            "--output-last-message",
            str(lastMessagePath),
            "-",
        ]

    def _defaultCodexCommand(self) -> list[str]:
        """获取默认 codex 可执行命令，Windows 优先使用本地安装路径。"""
        if os.name == "nt":
            commandPath = (
                self._findWindowsCodexExe()
                or shutil.which("codex.cmd")
                or shutil.which("codex.exe")
                or shutil.which("codex")
            )
            if commandPath:
                return [commandPath, "exec"]
        return ["codex", "exec"]

    def _findWindowsCodexExe(self) -> str | None:
        """在 VSCode 扩展目录中查找最近安装的 codex.exe。"""
        home = Path.home()
        extensionsRoot = home / ".vscode" / "extensions"
        if not extensionsRoot.exists():
            return None
        candidates = sorted(
            extensionsRoot.glob("openai.chatgpt-*/bin/windows-x86_64/codex.exe"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        if candidates:
            return str(candidates[0])
        return None

    def _buildChildEnv(self) -> dict[str, str]:
        """构建子进程环境变量，移除上游线程继承参数。"""
        env = dict(os.environ)
        env.pop("CODEX_INTERNAL_ORIGINATOR_OVERRIDE", None)
        env.pop("CODEX_THREAD_ID", None)
        return env

    def _taskTimeoutSeconds(self) -> int:
        """读取任务超时配置；无效值回退到 900 秒。"""
        raw = os.getenv("CODEX_TASK_TIMEOUT_SECONDS", "900").strip()
        try:
            return max(60, int(raw))
        except ValueError:
            return 900


def buildRunner(runnerName: str, command: list[str] | None = None) -> CodexRunner:
    """根据 runnerName 构造执行器实例。"""
    if runnerName == "mock":
        return MockCodexRunner()
    if runnerName == "dryRun":
        return DryRunRunner()
    if runnerName == "local":
        return LocalCodexRunner(command=command)
    raise ValueError(f"Unsupported runner: {runnerName}")
