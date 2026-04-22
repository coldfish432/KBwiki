from __future__ import annotations

from pathlib import Path

from kb.orchestrator.taskState import moveTask
from kb.paths import KBPaths
from kb.tasks import buildIngestTask, writeTask


def test_moveTaskMovesSingleTaskFileBetweenStatusFolders(repoRoot: Path) -> None:
    paths = KBPaths(repoRoot)
    rawPath = repoRoot / "raw" / "articles" / "sample.md"
    rawPath.write_text("# Sample\n\nBody.\n", encoding="utf-8")

    task = buildIngestTask(rawPath.relative_to(repoRoot))
    pendingPath = writeTask(paths, task, status="pending")

    runningPath = moveTask(paths, task, status="running")

    assert not pendingPath.exists()
    assert runningPath.exists()
    assert runningPath.parent == paths.taskRunning
    assert task.taskPath == runningPath.as_posix()
    assert task.status == "running"


def test_moveTaskOverwritesExistingTaskInPlace(repoRoot: Path) -> None:
    paths = KBPaths(repoRoot)
    rawPath = repoRoot / "raw" / "articles" / "sample.md"
    rawPath.write_text("# Sample\n\nBody.\n", encoding="utf-8")

    task = buildIngestTask(rawPath.relative_to(repoRoot))
    runningPath = writeTask(paths, task, status="running")
    originalText = runningPath.read_text(encoding="utf-8")

    task.errorMessage = "updated"
    rewrittenPath = moveTask(paths, task, status="running")

    assert rewrittenPath == runningPath
    assert rewrittenPath.exists()
    assert rewrittenPath.read_text(encoding="utf-8") != originalText
    assert "updated" in rewrittenPath.read_text(encoding="utf-8")
