from kb.models import PageRecord
from kb.paths import KBPaths
from kb.utils.timestamps import utcNowIso
from kb.wiki import rebuildIndex, upsertPage


def test_rebuildIndex(repoRoot) -> None:
    paths = KBPaths(repoRoot)
    page = PageRecord(
        pageType="topic",
        slug="compiledKnowledge",
        title="主题：Compiled Knowledge",
        summary="Compiled knowledge summary",
        tags=["topic"],
        body="# Topic: Compiled Knowledge\n\n## Summary\nCompiled knowledge summary\n",
        createdAt=utcNowIso(),
        updatedAt=utcNowIso(),
    )
    upsertPage(paths, page)
    rebuildIndex(paths)

    rootHub = paths.rootHub.read_text(encoding="utf-8")
    domainHub = paths.domainHub("general").read_text(encoding="utf-8")

    assert "[[general/general领域总览]]" in rootHub
    assert "[[general/topics/compiledKnowledge]]" in domainHub
    assert not paths.index.exists()
    assert not paths.domainIndex("general").exists()
