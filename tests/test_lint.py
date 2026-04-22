from kb.models import PageRecord
from kb.operations.lint import runLint
from kb.paths import KBPaths
from kb.utils.timestamps import utcNowIso
from kb.wiki import rebuildIndex, upsertPage


def test_lint_finds_orphan_page(repoRoot) -> None:
    paths = KBPaths(repoRoot)
    page = PageRecord(
        pageType="concept",
        slug="orphan",
        title="Orphan",
        summary="orphan summary",
        tags=["concept"],
        body="# Concept: Orphan\n\n## Summary\nStandalone page [source: test]\n",
        createdAt=utcNowIso(),
        updatedAt=utcNowIso(),
    )
    upsertPage(paths, page)
    rebuildIndex(paths)
    result = runLint(repoRoot)
    assert any(f.category == "orphan-page" for f in result.findings)
