from kb.utils.markdown import dumpFrontmatter, extractWikiLinks, parseFrontmatter


def test_frontmatter_roundtrip() -> None:
    text = dumpFrontmatter({"type": "source", "title": "Test", "tags": ["a"]}) + "\nBody\n"
    metadata, body = parseFrontmatter(text)
    assert metadata["type"] == "source"
    assert metadata["title"] == "Test"
    assert body.strip() == "Body"


def test_extractWikiLinks() -> None:
    assert extractWikiLinks("See [[topics/test]] and [[sources/a]].") == ["topics/test", "sources/a"]
