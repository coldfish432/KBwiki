from __future__ import annotations

import subprocess
from pathlib import Path

from kb.models import TaskRecord
from kb.orchestrator.taskRunner import LocalCodexRunner, buildCodexPrompt


def buildTask(repoRoot: Path) -> TaskRecord:
    return TaskRecord(
        taskId="ingest__sample__2026-04-20T00-00-00+00-00",
        taskType="ingest",
        sourceSlug="sample",
        rawPath="raw/articles/sample.md",
        domain="general",
        createdAt="2026-04-20T00:00:00+00:00",
        goal="Read the raw source and update the wiki.",
        allowedReadPaths=["raw/articles/sample.md", "wiki/", "schemas/AGENTS.md"],
        allowedWritePaths=["wiki/general/sources/", "wiki/index.md", "wiki/log.md"],
        requiredOutputs=["Create or update the source page."],
        constraints=["Do not modify raw files."],
        doneDefinition=["Source page exists."],
        taskPath=(repoRoot / "tasks" / "pending" / "sample.md").as_posix(),
    )


def test_buildCodexPromptContainsTaskRules(repoRoot: Path) -> None:
    task = buildTask(repoRoot)
    prompt = buildCodexPrompt(task)
    assert "Do not modify raw/" in prompt
    assert "raw/articles/sample.md" in prompt
    assert "wiki/general/sources/" in prompt
    assert "Simplified Chinese" in prompt


def test_localRunnerUsesCodexExec(monkeypatch, repoRoot: Path) -> None:
    task = buildTask(repoRoot)
    (repoRoot / "tasks" / "pending").mkdir(parents=True, exist_ok=True)
    Path(task.taskPath).write_text("task", encoding="utf-8")
    captured: dict[str, object] = {}

    def fakeRun(command, **kwargs):
        captured["command"] = command
        captured["input"] = kwargs.get("input")
        captured["env"] = kwargs.get("env")
        return subprocess.CompletedProcess(command, 0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", fakeRun)
    runner = LocalCodexRunner()
    result = runner.runTask(repoRoot, task)

    assert result.success is True
    assert captured["command"][1] == "exec"
    assert "--skip-git-repo-check" in captured["command"]
    assert captured["input"] == buildCodexPrompt(task)
    assert "CODEX_INTERNAL_ORIGINATOR_OVERRIDE" not in captured["env"]
    assert "CODEX_THREAD_ID" not in captured["env"]


def test_localRunnerPrefersCodexCmdOnWindows(monkeypatch, repoRoot: Path) -> None:
    task = buildTask(repoRoot)
    runner = LocalCodexRunner()

    monkeypatch.setattr("kb.orchestrator.taskRunner.os.name", "nt")
    monkeypatch.setattr(LocalCodexRunner, "_findWindowsCodexExe", lambda self: None)

    def fakeWhich(name: str) -> str | None:
        if name == "codex.cmd":
            return r"C:\Users\yuan\AppData\Roaming\npm\codex.cmd"
        return None

    monkeypatch.setattr("kb.orchestrator.taskRunner.shutil.which", fakeWhich)

    command = runner._buildCommand(repoRoot, task, configuredCommand=None)

    assert command[0].endswith("codex.cmd")
    assert command[1] == "exec"


def test_localRunnerPrefersVscodeCodexExeOnWindows(monkeypatch, repoRoot: Path) -> None:
    task = buildTask(repoRoot)
    runner = LocalCodexRunner()

    monkeypatch.setattr("kb.orchestrator.taskRunner.os.name", "nt")
    monkeypatch.setattr(
        LocalCodexRunner,
        "_findWindowsCodexExe",
        lambda self: r"C:\Users\yuan\.vscode\extensions\openai.chatgpt-26.415.20818-win32-x64\bin\windows-x86_64\codex.exe",
    )
    monkeypatch.setattr("kb.orchestrator.taskRunner.shutil.which", lambda name: r"C:\Users\yuan\AppData\Roaming\npm\codex.cmd")

    command = runner._buildCommand(repoRoot, task, configuredCommand=None)

    assert command[0].endswith("codex.exe")
    assert command[1] == "exec"
