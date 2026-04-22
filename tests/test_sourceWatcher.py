from __future__ import annotations

from pathlib import Path

from kb.orchestrator.sourceWatcher import SourceWatcher


def test_scanPendingSourcesWaitsForStableFile(repoRoot: Path) -> None:
    rawPath = repoRoot / "raw" / "articles" / "incoming.md"
    rawPath.write_text("# Incoming\n\nFirst draft.\n", encoding="utf-8")
    watcher = SourceWatcher(repoRoot, [Path("raw/articles")], settleScans=2)

    assert watcher.scanPendingSources() == []
    assert watcher.scanPendingSources() == [rawPath]


def test_scanPendingSourcesSkipsIngestedSource(repoRoot: Path) -> None:
    rawPath = repoRoot / "raw" / "articles" / "incoming.md"
    rawPath.write_text("# Incoming\n\nReady.\n", encoding="utf-8")
    sourcePage = repoRoot / "wiki" / "sources" / "incoming.md"
    sourcePage.write_text("# 来源：Incoming\n", encoding="utf-8")
    watcher = SourceWatcher(repoRoot, [Path("raw/articles")], settleScans=1)

    assert watcher.scanPendingSources() == []
