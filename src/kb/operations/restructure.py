"""src/kb/operations/restructure.py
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

from kb.paths import KBPaths
from kb.utils.files import atomicWrite
from kb.utils.markdown import stripFrontmatter
from kb.wiki import appendLogEvent, rebuildIndex


PAGE_TYPE_FOLDERS = ("sources", "topics", "concepts", "entities", "comparisons", "analyses")
DOMAIN_KEYWORDS: dict[str, set[str]] = {
    "agent": {
        "agent",
        "orchestrator",
        "tool",
        "workflow",
        "llm",
        "rag",
        "instruction",
        "gpt",
        "llama",
        "retrieval",
        "assistant",
        "benchmark",
    },
    "gameMod": {
        "mod",
        "modding",
        "slay",
        "spire",
        "basemod",
        "modthespire",
        "jar",
        "maven",
        "workshop",
        "plugin",
        "game",
        "patch",
    },
}


def restructureKnowledgeBase(repoRoot: Path) -> list[str]:
    paths = KBPaths(repoRoot)
    paths.ensure()
    changed: list[str] = []

    movedRefs: dict[str, str] = {}
    eventFlow: list[str] = []
    changed.extend(_migrateLegacyIntoGeneral(paths, movedRefs, eventFlow))
    changed.extend(_reclusterGeneralPages(paths, movedRefs, eventFlow))

    if movedRefs:
        changed.extend(_rewriteRefs(paths, movedRefs))

    rebuildIndex(paths)
    appendLogEvent(paths, "restructure", "knowledge-structure", [], sorted(set(changed + eventFlow)))
    return sorted(set(changed))


def _migrateLegacyIntoGeneral(paths: KBPaths, movedRefs: dict[str, str], eventFlow: list[str]) -> list[str]:
    changed: list[str] = []
    for folderName in PAGE_TYPE_FOLDERS:
        legacyFolder = paths.wiki / folderName
        targetFolder = paths.domainRoot("general") / folderName
        if not legacyFolder.exists():
            continue
        for sourcePath in legacyFolder.glob("*.md"):
            targetPath = targetFolder / sourcePath.name
            targetFolder.mkdir(parents=True, exist_ok=True)
            if not targetPath.exists():
                targetPath.write_text(sourcePath.read_text(encoding="utf-8"), encoding="utf-8")
                sourcePath.unlink()
                changed.append(targetPath.relative_to(paths.repoRoot).as_posix())
                eventFlow.append(f"merge(high): {sourcePath.relative_to(paths.repoRoot).as_posix()} -> {targetPath.relative_to(paths.repoRoot).as_posix()}")
            movedRefs[f"{folderName}/{sourcePath.stem}"] = f"general/{folderName}/{sourcePath.stem}"
    return changed


def _reclusterGeneralPages(paths: KBPaths, movedRefs: dict[str, str], eventFlow: list[str]) -> list[str]:
    changed: list[str] = []
    existingDomains = [item for item in paths.listDomains() if item != "general"]
    allDomains = set(existingDomains)

    scoredPages: list[tuple[Path, str, str, int]] = []
    for folderName in PAGE_TYPE_FOLDERS:
        folder = paths.domainRoot("general") / folderName
        if not folder.exists():
            continue
        for pagePath in folder.glob("*.md"):
            targetDomain, confidence, score = _classifyPage(pagePath, knownDomains=allDomains | set(DOMAIN_KEYWORDS))
            if targetDomain is None:
                continue
            scoredPages.append((pagePath, targetDomain, confidence, score))

    # Reuse existing domains first. Create new domains conservatively.
    proposalsByDomain: dict[str, list[Path]] = {}
    for pagePath, domain, confidence, _ in scoredPages:
        if confidence != "high":
            continue
        proposalsByDomain.setdefault(domain, []).append(pagePath)
    for domain, pages in proposalsByDomain.items():
        if domain in allDomains:
            continue
        if len(pages) >= 4:
            allDomains.add(domain)

    for pagePath, domain, confidence, score in scoredPages:
        if domain not in allDomains:
            continue
        if confidence != "high":
            continue
        pageTypeFolder = pagePath.parent.name
        targetPath = paths.domainRoot(domain) / pageTypeFolder / pagePath.name
        targetPath.parent.mkdir(parents=True, exist_ok=True)
        if targetPath.exists():
            merged = _mergePageIntoTarget(targetPath, pagePath, domain=domain, score=score)
            if not merged:
                continue
            eventFlow.append(f"merge(high): {pagePath.relative_to(paths.repoRoot).as_posix()} -> {targetPath.relative_to(paths.repoRoot).as_posix()} score={score}")
        else:
            targetPath.write_text(pagePath.read_text(encoding="utf-8"), encoding="utf-8")
            eventFlow.append(f"move(high): {pagePath.relative_to(paths.repoRoot).as_posix()} -> {targetPath.relative_to(paths.repoRoot).as_posix()} score={score}")
        pagePath.unlink()
        oldRef = f"general/{pageTypeFolder}/{pagePath.stem}"
        newRef = f"{domain}/{pageTypeFolder}/{pagePath.stem}"
        movedRefs[oldRef] = newRef
        changed.append(targetPath.relative_to(paths.repoRoot).as_posix())
    return changed


def _classifyPage(pagePath: Path, *, knownDomains: set[str]) -> tuple[str | None, str, int]:
    content = pagePath.read_text(encoding="utf-8")
    linkScores = _scoreDomainLinks(content, knownDomains)
    if linkScores:
        rankedLinks = sorted(((score, domain) for domain, score in linkScores.items()), reverse=True)
        bestLinkScore, bestLinkDomain = rankedLinks[0]
        secondLinkScore = rankedLinks[1][0] if len(rankedLinks) > 1 else 0
        if bestLinkScore >= max(3, secondLinkScore + 2):
            return bestLinkDomain, "high", 100 + bestLinkScore
        if bestLinkScore >= max(2, secondLinkScore + 1):
            return bestLinkDomain, "medium", 100 + bestLinkScore

    tokens = _tokenize(f"{pagePath.stem}\n{content}")
    if not tokens:
        return None, "low", 0
    scored: list[tuple[int, str]] = []
    for domain, keywords in DOMAIN_KEYWORDS.items():
        score = len(tokens & keywords)
        if score:
            scored.append((score, domain))
    if not scored:
        return None, "low", 0
    scored.sort(reverse=True)
    bestScore, bestDomain = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0
    if bestScore >= max(4, second + 2):
        return bestDomain, "high", bestScore
    if bestScore >= max(2, second + 1):
        return bestDomain, "medium", bestScore
    return None, "low", bestScore


def _mergePageIntoTarget(targetPath: Path, sourcePath: Path, *, domain: str, score: int) -> bool:
    targetText = targetPath.read_text(encoding="utf-8")
    sourceBody = stripFrontmatter(sourcePath.read_text(encoding="utf-8")).strip()
    if not sourceBody:
        return False
    marker = f"<!-- merged-from: general/{sourcePath.parent.name}/{sourcePath.stem} -->"
    if marker in targetText:
        return True
    mergedBlock = "\n\n".join(
        [
            marker,
            f"## 合并记录（高置信度）",
            f"- 来源：`general/{sourcePath.parent.name}/{sourcePath.stem}`",
            f"- 目标：`{domain}/{targetPath.parent.name}/{targetPath.stem}`",
            f"- 置信度：high (score={score})",
            "",
            sourceBody,
        ]
    )
    atomicWrite(targetPath, targetText.rstrip() + "\n\n" + mergedBlock + "\n")
    return True


def _scoreDomainLinks(content: str, knownDomains: set[str]) -> dict[str, int]:
    scores: dict[str, int] = {}
    for linkTarget in re.findall(r"\[\[([^\]|#]+)", content):
        normalized = linkTarget.strip().replace("\\", "/")
        if "/" not in normalized:
            continue
        domain = normalized.split("/", 1)[0]
        if domain in knownDomains and domain != "general":
            scores[domain] = scores.get(domain, 0) + 1
    return scores


def _tokenize(text: str) -> set[str]:
    normalized = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    parts = re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", normalized)
    return {part.casefold() for part in parts if len(part) >= 2}


def _rewriteRefs(paths: KBPaths, movedRefs: dict[str, str]) -> list[str]:
    changed: list[str] = []
    for markdownPath in paths.repoRoot.glob("wiki/**/*.md"):
        text = markdownPath.read_text(encoding="utf-8")
        updated = text
        for oldRef, newRef in movedRefs.items():
            updated = re.sub(rf"\[\[{re.escape(oldRef)}\]\]", f"[[{newRef}]]", updated)
            updated = updated.replace(f"`{oldRef}`", f"`{newRef}`")
        if updated != text:
            atomicWrite(markdownPath, updated)
            changed.append(markdownPath.relative_to(paths.repoRoot).as_posix())
    return changed
