from __future__ import annotations

from pathlib import Path

from kb.orchestrator import IngestOrchestrator
from kb.orchestrator.taskRunner import MockCodexRunner


def test_detectNewSources(repoRoot: Path) -> None:
    rawPath = repoRoot / "raw" / "articles" / "newSource.md"
    rawPath.write_text("# New Source\n\nA new raw source.\n", encoding="utf-8")
    orchestrator = IngestOrchestrator(repoRoot, MockCodexRunner())
    detected = orchestrator.detectNewSources()
    assert rawPath in detected


def test_mockRunnerCompletesIngestTask(repoRoot: Path) -> None:
    rawPath = repoRoot / "raw" / "articles" / "newSource.md"
    rawPath.write_text(
        "# New Source\n\nA persistent wiki compiles knowledge from immutable raw files.\n",
        encoding="utf-8",
    )
    orchestrator = IngestOrchestrator(repoRoot, MockCodexRunner())
    task = orchestrator.createIngestTask(rawPath)
    task = orchestrator.runIngestTask(task)

    assert task.status == "completed"
    assert task.reportPath is not None
    sourcePage = repoRoot / "wiki" / "general" / "sources" / "newsource.md"
    metaPage = repoRoot / "wiki" / "_meta" / "general" / "sources" / "newsource.md"
    assert sourcePage.exists()
    assert metaPage.exists()
    sourceText = sourcePage.read_text(encoding="utf-8")
    metaText = metaPage.read_text(encoding="utf-8")
    assert "^p-0001" in metaText
    assert "../../_meta/general/sources/newsource.md#^p-0001" in sourceText
    assert (repoRoot / "tasks" / "completed" / f"{task.taskId}.md").exists()
