from kb.parsers.markdownParser import parseMarkdown
from kb.parsers.textParser import parseText


def test_parseMarkdown(repoRoot) -> None:
    path = repoRoot / "raw" / "articles" / "sample.md"
    path.write_text("# Sample\n\nBody text\n", encoding="utf-8")
    doc = parseMarkdown(path)
    assert doc.title == "Sample"
    assert "Body text" in doc.body


def test_parseText(repoRoot) -> None:
    path = repoRoot / "raw" / "notes" / "sample.txt"
    path.write_text("First line\nSecond line\n", encoding="utf-8")
    doc = parseText(path)
    assert doc.title == "First line"
