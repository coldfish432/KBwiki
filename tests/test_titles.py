from __future__ import annotations

from pathlib import Path

from kb.operations.ingest import ingestSource
from kb.operations.query import runQuery
from kb.utils.markdown import parseFrontmatter


def test_ingestGeneratedTitlesUseChinesePrefixes(repoRoot: Path) -> None:
    rawPath = repoRoot / "raw" / "articles" / "sample.md"
    rawPath.write_text("# GPT-4\n\nInstruction tuning with GPT-4.\n", encoding="utf-8")

    ingestSource(repoRoot, rawPath, persistAnalysisPage=True)

    sourceMeta, _ = parseFrontmatter((repoRoot / "wiki" / "general" / "sources" / "sample.md").read_text(encoding="utf-8"))
    assert str(sourceMeta["title"]).startswith("来源：")


def test_savedQueryPagesUseChineseTitles(repoRoot: Path) -> None:
    sourcePath = repoRoot / "wiki" / "general" / "sources" / "sample.md"
    sourcePath.parent.mkdir(parents=True, exist_ok=True)
    sourcePath.write_text(
        "---\n"
        "type: source\n"
        "title: 来源：GPT-4\n"
        "domain: general\n"
        "domainConfidence: high\n"
        "domainSource: ingest\n"
        "createdAt: 2026-04-20T00:00:00+00:00\n"
        "updatedAt: 2026-04-20T00:00:00+00:00\n"
        "tags: [source]\n"
        "---\n\n"
        "# 来源：GPT-4\n\n## 摘要\nTest body.\n",
        encoding="utf-8",
    )

    result = runQuery(repoRoot, "GPT-4 讲了什么？", save="analysis")
    savedPath = repoRoot / "wiki" / f"{result.savedPage}.md"
    meta, _ = parseFrontmatter(savedPath.read_text(encoding="utf-8"))
    assert str(meta["title"]).startswith("分析：")

