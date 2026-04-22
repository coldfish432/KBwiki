"""src/kb/parsers/markitdownParser.py
----------------------------------------
模块用途：原始内容解析层，将输入材料统一转换为可消费结构。
主要职责：
    1. 识别文件类型并提取正文、标题及元信息。
    2. 向上游提供稳定的 SourceDocument/文本结果。
输入输出：输入：文件路径或原始文本。输出：标准化解析结果。
边界约束：解析异常需显式抛错或返回失败态，不静默吞错。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path
import re
import sys
from urllib.parse import urlparse

from kb.models import SourceDocument


def _ensureMarkItDownOnPath() -> None:
    repoRoot = Path(__file__).resolve().parents[3]
    localSrc = repoRoot / "third_party" / "markitdown" / "packages" / "markitdown" / "src"
    if localSrc.exists():
        localSrcPath = str(localSrc)
        if localSrcPath not in sys.path:
            sys.path.insert(0, localSrcPath)


def _extractYoutubeUrlFromText(text: str) -> str | None:
    candidate = text.strip()
    if not candidate:
        return None
    if "\n" in candidate:
        return None
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"}:
        return None
    host = (parsed.netloc or "").lower()
    if "youtube.com" in host or "youtu.be" in host:
        return candidate
    return None


def parseWithMarkItDown(path: Path) -> SourceDocument:
    _ensureMarkItDownOnPath()
    try:
        from markitdown import MarkItDown  # type: ignore
    except Exception as exc:
        raise RuntimeError(
            "MarkItDown is required. Install local package with "
            "`pip install -e third_party/markitdown/packages/markitdown[all]`."
        ) from exc

    md = MarkItDown(enable_plugins=False)
    suffix = path.suffix.lower()

    # 支持“上传一个仅包含 YouTube URL 的文本文件”触发 YouTube 转写。
    if suffix in {".txt", ".md", ".url"}:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        youtubeUrl = _extractYoutubeUrlFromText(raw)
        if youtubeUrl:
            converted = md.convert_url(youtubeUrl)
            title = converted.title or path.stem
            body = converted.markdown.strip()
            return SourceDocument(title=title, sourcePath=path, body=body, contentType="youtube")

    converted = md.convert_local(path)
    body = converted.markdown.strip()
    title = (converted.title or "").strip()
    if not title:
        for line in body.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
    if not title:
        for line in body.splitlines():
            line = line.strip()
            if line:
                title = line[:80]
                break
    if not title:
        title = path.stem

    # 保证 body 非空，避免后续提取阶段崩溃。
    if not body:
        body = f"# {title}\n\n(内容为空或仅包含不可提取元素)"

    inferredType = re.sub(r"^\.", "", suffix) or "document"
    return SourceDocument(title=title, sourcePath=path, body=body, contentType=inferredType)
