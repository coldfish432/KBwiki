"""src/kb/operations/lint.py
----------------------------------------
模块用途：业务操作层，对外暴露 ingest/query/lint/restructure 入口。
主要职责：
    1. 封装跨模块调用顺序，减少脚本层耦合。
    2. 返回结构化结果供 CLI、Bridge 与测试复用。
输入输出：输入：运行参数、仓库路径、任务上下文。输出：操作结果对象与产物路径。
边界约束：保持接口稳定；变更时同步更新调用脚本与测试。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path
import yaml

from kb.models import LintFinding, LintResult
from kb.paths import KBPaths
from kb.utils.files import atomicWrite
from kb.utils.markdown import extractSourceRefs, extractWikiLinks, parseFrontmatter
from kb.utils.slug import slugify
from kb.wiki import appendLogEvent


def _allPages(paths: KBPaths) -> list[Path]:
    pages: list[Path] = []
    for folder in paths.iterDomainPageDirs():
        if not folder.exists():
            continue
        pages.extend(sorted(folder.glob("*.md")))
    return pages


def _pageRef(path: Path) -> str:
    return f"{path.parent.parent.name}/{path.parent.name}/{path.stem}"


def runLint(repoRoot: Path, *, fixSuggestions: bool = False) -> LintResult:
    paths = KBPaths(repoRoot)
    paths.ensure()
    pages = _allPages(paths)
    pageRefs = {_pageRef(path): path for path in pages}
    incoming: dict[str, int] = {ref: 0 for ref in pageRefs}
    findings: list[LintFinding] = []

    for path in pages:
        text = path.read_text(encoding="utf-8")
        ref = _pageRef(path)
        try:
            metadata, body = parseFrontmatter(text)
        except yaml.YAMLError as exc:
            findings.append(LintFinding(category="invalid-frontmatter", page=ref, detail=str(exc).splitlines()[0]))
            continue
        pageType = str(metadata.get("type", ""))
        for link in extractWikiLinks(text):
            if link not in pageRefs:
                findings.append(LintFinding(category="broken-link", page=ref, detail=f"Missing target: {link}"))
            else:
                incoming[link] += 1

        if metadata.get("type") != "source" and not extractSourceRefs(text):
            findings.append(LintFinding(category="missing-source-trace", page=ref, detail="No `[source: ...]` reference found."))

        title = str(metadata.get("title", path.stem))
        normalized = slugify(title)
        duplicates = []
        for other in pages:
            if other == path:
                continue
            try:
                otherMeta, _ = parseFrontmatter(other.read_text(encoding="utf-8"))
            except yaml.YAMLError:
                continue
            if str(otherMeta.get("type", "")) != pageType:
                continue
            if slugify(str(otherMeta.get("title", other.stem))) == normalized:
                duplicates.append(other)
        if duplicates:
            findings.append(LintFinding(category="possible-duplicate", page=ref, detail=f"Shares normalized title `{normalized}`."))

        if ref not in {"general/sources/index", "general/sources/log"} and "## Summary" not in body and metadata.get("type") != "analysis":
            findings.append(LintFinding(category="thin-page", page=ref, detail="Expected a Summary section."))

    for ref, count in incoming.items():
        if count == 0 and "/sources/" not in ref:
            findings.append(LintFinding(category="orphan-page", page=ref, detail="Page has no inbound wiki links."))

    indexText = paths.index.read_text(encoding="utf-8") if paths.index.exists() else ""
    for ref in pageRefs:
        if f"[[{ref}]]" not in indexText:
            findings.append(LintFinding(category="missing-from-index", page=ref, detail="Page not listed in index.md."))

    reportLines = ["# Lint Report", ""]
    if not findings:
        reportLines.append("No issues found.")
    else:
        for finding in findings:
            page = f" ({finding.page})" if finding.page else ""
            reportLines.append(f"- **{finding.category}**{page}: {finding.detail}")
    if fixSuggestions:
        reportLines.extend(["", "## Suggested Fixes", "- Add missing wiki pages or remove broken links.", "- Add `[source: ...]` trace markers to synthesized pages.", "- Link orphan pages from topic or source pages."])

    reportPath = paths.outputLint / "lint-report.md"
    atomicWrite(reportPath, "\n".join(reportLines).rstrip() + "\n")
    appendLogEvent(paths, "lint", "wiki", [], [f"outputs/{reportPath.stem}"])
    return LintResult(findings=findings, reportPath=reportPath.as_posix())
