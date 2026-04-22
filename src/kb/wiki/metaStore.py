"""元文档写入与段落锚点工具。"""

from __future__ import annotations

import re
from pathlib import Path

from kb.models import SourceDocument
from kb.paths import KBPaths
from kb.utils.files import atomicWrite
from kb.utils.markdown import dumpFrontmatter
from kb.utils.timestamps import utcNowIso

_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")


def _isAnchorableParagraph(block: str) -> bool:
    stripped = block.strip()
    if not stripped:
        return False
    if stripped.startswith("#"):
        return False
    if stripped in {"---", "***", "___"}:
        return False
    return True


def addParagraphAnchors(markdownBody: str) -> tuple[str, list[str]]:
    """为 Markdown 正文按段落追加 `^p-xxxx` 锚点。"""

    normalized = markdownBody.replace("\r\n", "\n").strip()
    if not normalized:
        return "", []

    blocks = _PARAGRAPH_SPLIT_RE.split(normalized)
    anchors: list[str] = []
    renderedBlocks: list[str] = []
    index = 1
    for block in blocks:
        stripped = block.strip()
        if not stripped:
            continue
        renderedBlocks.append(stripped)
        if _isAnchorableParagraph(stripped):
            anchor = f"^p-{index:04d}"
            renderedBlocks.append(anchor)
            anchors.append(anchor)
            index += 1
    return "\n\n".join(renderedBlocks).rstrip() + "\n", anchors


def writeMetaDocument(paths: KBPaths, document: SourceDocument, domain: str, sourceSlug: str) -> tuple[Path, list[str]]:
    """写入元文档并返回文件路径与段落锚点列表。"""

    metaPath = paths.metaSourcePage(domain, sourceSlug)
    anchoredBody, anchors = addParagraphAnchors(document.body)
    now = utcNowIso()
    metadata = {
        "type": "metaSource",
        "title": document.title,
        "domain": domain,
        "sourceSlug": sourceSlug,
        "originPath": document.sourcePath.as_posix(),
        "contentType": document.contentType,
        "createdAt": now,
        "updatedAt": now,
        "anchorCount": len(anchors),
    }
    content = "\n".join(
        [
            dumpFrontmatter(metadata).strip(),
            "",
            f"# 元文档：{document.title}",
            "",
            f"- 原始文件：`{document.sourcePath.as_posix()}`",
            "",
            anchoredBody.rstrip(),
            "",
        ]
    )
    atomicWrite(metaPath, content)
    return metaPath, anchors
