from kb.paths import KBPaths
from kb.wiki import appendLogEvent


def test_appendLogEvent(repoRoot) -> None:
    paths = KBPaths(repoRoot)
    appendLogEvent(paths, "ingest", "sample", ["sources/sample"], ["topics/test"])
    text = paths.log.read_text(encoding="utf-8")
    assert "ingest | sample" in text
    assert "- created: sources/sample" in text
