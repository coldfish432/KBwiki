"""src/kb/orchestrator/changeValidator.py
----------------------------------------
模块用途：编排层实现，负责任务生命周期与写入事务协调。
主要职责：
    1. 组织 ingest / restructure / rollback 等多阶段流程。
    2. 管理任务状态迁移、失败回滚与运行追踪。
输入输出：输入：任务文件、路径上下文、外部执行结果。输出：任务状态与落盘副作用。
边界约束：保证幂等、可回滚，禁止越权写入 raw 原始目录。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

from kb.models import TaskRecord
from kb.paths import KBPaths
from kb.utils.markdown import extractMarkdownLinks, extractWikiLinks


def _pageExists(paths: KBPaths, ref: str) -> bool:
    return (paths.repoRoot / "wiki" / f"{ref}.md").exists()


def _isExternalMarkdownLink(target: str) -> bool:
    parsed = urlparse(target)
    return parsed.scheme in {"http", "https", "mailto"}


def _validateMetaMarkdownLink(paths: KBPaths, sourcePath: Path, target: str) -> str | None:
    if _isExternalMarkdownLink(target):
        return None

    linkPath = target
    anchor = ""
    if "#" in target:
        linkPath, anchor = target.split("#", 1)
    if not linkPath.endswith(".md"):
        return None

    resolvedPath = (sourcePath.parent / linkPath).resolve()
    try:
        resolvedPath.relative_to(paths.repoRoot.resolve())
    except ValueError:
        return f"Markdown link escapes repo root in {sourcePath.relative_to(paths.repoRoot).as_posix()}: {target}"

    if not resolvedPath.exists():
        return f"Missing markdown target in {sourcePath.relative_to(paths.repoRoot).as_posix()}: {target}"

    if anchor.startswith("^"):
        targetText = resolvedPath.read_text(encoding="utf-8")
        anchorLine = anchor.strip()
        if anchorLine not in targetText.splitlines():
            return f"Missing anchor `{anchor}` in {resolvedPath.relative_to(paths.repoRoot).as_posix()} (from {sourcePath.relative_to(paths.repoRoot).as_posix()})"
    return None


def validateTaskChanges(paths: KBPaths, task: TaskRecord, changedFiles: list[str]) -> list[str]:
    errors: list[str] = []

    if task.taskType == "ingest":
        sourcePage = paths.pageDir(task.domain, "source") / f"{task.sourceSlug}.md"
        if not sourcePage.exists():
            errors.append(f"Missing source page: {sourcePage.relative_to(paths.repoRoot).as_posix()}")
        metaSourcePage = paths.metaSourcePage(task.domain, task.sourceSlug)
        if not metaSourcePage.exists():
            errors.append(f"Missing meta source page: {metaSourcePage.relative_to(paths.repoRoot).as_posix()}")
        domainHub = paths.domainHub(task.domain)
        if not domainHub.exists():
            errors.append(f"Domain hub is missing: {domainHub.relative_to(paths.repoRoot).as_posix()}")
        else:
            domainHubText = domainHub.read_text(encoding="utf-8")
            if f"[[{task.domain}/sources/{task.sourceSlug}]]" not in domainHubText:
                errors.append("Domain hub does not reference the source page.")

    if not paths.rootHub.exists():
        errors.append("Root hub is missing.")
    if task.taskType == "restructure":
        forbiddenIndexes = [paths.index, *(paths.domainIndex(domain) for domain in paths.listDomains())]
        for indexPath in forbiddenIndexes:
            if indexPath.exists():
                errors.append(f"Legacy index file must not exist after restructure: {indexPath.relative_to(paths.repoRoot).as_posix()}")
    if not paths.log.exists():
        errors.append("Log file is missing.")
    elif "wiki/log.md" not in changedFiles:
        errors.append("Log was not updated.")

    wikiFiles: list[Path] = []
    for base in paths.iterDomainPageDirs():
        if base.exists():
            wikiFiles.extend(base.glob("*.md"))
    legacyBases = [
        paths.repoRoot / "wiki" / "sources",
        paths.repoRoot / "wiki" / "topics",
        paths.repoRoot / "wiki" / "concepts",
        paths.repoRoot / "wiki" / "entities",
        paths.repoRoot / "wiki" / "comparisons",
        paths.repoRoot / "wiki" / "analyses",
    ]
    for base in legacyBases:
        if base.exists():
            wikiFiles.extend(base.glob("*.md"))
    wikiFiles.extend(path for path in [paths.rootHub, paths.log, *(paths.domainHub(domain) for domain in paths.listDomains())] if path.exists())
    # legacy index files may still exist in user workspace; validate links but do not require them.
    legacyIndexes = [paths.index, *(paths.domainIndex(domain) for domain in paths.listDomains())]
    wikiFiles.extend(path for path in legacyIndexes if path.exists())

    for path in wikiFiles:
        text = path.read_text(encoding="utf-8")
        for link in extractWikiLinks(text):
            if not _pageExists(paths, link):
                errors.append(f"Invalid wiki link in {path.relative_to(paths.repoRoot).as_posix()}: {link}")
        for link in extractMarkdownLinks(text):
            markdownError = _validateMetaMarkdownLink(paths, path, link)
            if markdownError:
                errors.append(markdownError)
    return sorted(set(errors))
