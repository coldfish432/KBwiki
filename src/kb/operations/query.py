"""src/kb/operations/query.py
----------------------------------------
模块用途：业务操作层，对外暴露 ingest/query/lint/restructure 入口。
主要职责：
    1. 封装跨模块调用顺序，减少脚本层耦合。
    2. 返回结构化结果供 CLI、Bridge 与测试复用。
输入输出：输入：运行参数、仓库路径、任务上下文。输出：操作结果对象与产物路径。
边界约束：保持接口稳定；变更时同步更新调用脚本与测试。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

import re
from pathlib import Path

from kb.models import PageRecord, QueryResult
from kb.paths import KBPaths
from kb.utils.markdown import parseFrontmatter
from kb.utils.slug import pageNameSlug, slugify
from kb.utils.timestamps import utcNowIso
from kb.wiki import appendLogEvent, upsertPage


def _score(question: str, title: str, body: str, path: Path) -> int:
    qTerms = set(re.findall(r"[a-zA-Z0-9\-]{3,}", question.lower()))
    haystack = f"{title} {body} {path.stem}".lower()
    return sum(1 for term in qTerms if term in haystack)


def _loadPages(paths: KBPaths) -> list[tuple[Path, dict[str, object], str]]:
    pages: list[tuple[Path, dict[str, object], str]] = []
    for folder in paths.iterDomainPageDirs():
        if not folder.exists():
            continue
        for path in sorted(folder.glob("*.md")):
            metadata, body = parseFrontmatter(path.read_text(encoding="utf-8"))
            pages.append((path, metadata, body))
    return pages


def _synthesize(question: str, selected: list[tuple[Path, dict[str, object], str]]) -> str:
    lines = ["# 回答", "", f"问题：{question}", "", "## 综合结论"]
    if not selected:
        lines.append("没有找到相关的 wiki 页面。")
        return "\n".join(lines) + "\n"
    for path, metadata, body in selected:
        title = str(metadata.get("title", path.stem))
        summary = next(
            (line.strip().lstrip("- ").strip() for line in body.splitlines() if line.strip() and not line.lstrip().startswith("#")),
            "",
        )
        lines.append(f"- **{title}**: {summary[:220]} [source: {path.stem}]")
    lines.extend(["", "## 参考页面"])
    lines.extend(f"- [[{path.parent.parent.name}/{path.parent.name}/{path.stem}]]" for path, _, _ in selected)
    return "\n".join(lines) + "\n"


def _saveResult(paths: KBPaths, question: str, answer: str, save: str) -> str:
    pageType = "analysis" if save == "analysis" else "comparison"
    title = f"分析：{question}" if pageType == "analysis" else f"对比：{question}"
    slug = pageNameSlug(title)[:80]
    page = PageRecord(
        pageType=pageType,
        slug=slug,
        title=title,
        domain="general",
        summary=question,
        tags=[pageType, "query"],
        body=answer,
        createdAt=utcNowIso(),
        updatedAt=utcNowIso(),
    )
    path, _ = upsertPage(paths, page)
    return f"{path.parent.parent.name}/{path.parent.name}/{path.stem}"


def runQuery(repoRoot: Path, question: str, *, topK: int = 5, save: str | None = None) -> QueryResult:
    paths = KBPaths(repoRoot)
    paths.ensure()
    pages = _loadPages(paths)
    ranked = sorted(
        pages,
        key=lambda item: _score(question, str(item[1].get("title", "")), item[2], item[0]),
        reverse=True,
    )
    selected = [item for item in ranked[:topK] if _score(question, str(item[1].get("title", "")), item[2], item[0]) > 0]
    if not selected:
        selected = ranked[: min(topK, 3)]
    answer = _synthesize(question, selected)
    savedPage = None
    if save:
        savedPage = _saveResult(paths, question, answer, save)
    appendLogEvent(paths, "query", slugify(question)[:80], [], [savedPage] if savedPage else [])
    return QueryResult(
        question=question,
        answerMarkdown=answer,
        contextPages=[f"{path.parent.parent.name}/{path.parent.name}/{path.stem}" for path, _, _ in selected],
        savedPage=savedPage,
    )
