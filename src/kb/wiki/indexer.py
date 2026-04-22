"""src/kb/wiki/indexer.py
----------------------------------------
模块用途：Wiki 页面生成与维护层，负责渲染、链接与索引更新。
主要职责：
    1. 根据 PageRecord 生成标准化页面内容。
    2. 维护跨页链接关系与目录索引一致性。
输入输出：输入：页面记录与模板参数。输出：wiki/*.md 文件更新。
边界约束：避免破坏既有链接；更新后保证引用可解析。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path
import re

from kb.paths import KBPaths
from kb.utils.files import atomicWrite
from kb.utils.markdown import parseFrontmatter
from kb.wiki.pageTypes import INDEX_SECTIONS, PAGE_DIRS


def iterPages(paths: KBPaths) -> list[tuple[str, str, Path, dict[str, object], str]]:
    pages: list[tuple[str, str, Path, dict[str, object], str]] = []
    for domain in paths.listDomains():
        for pageType in INDEX_SECTIONS:
            folder = paths.pageDir(domain, pageType)
            if not folder.exists():
                continue
            for path in sorted(folder.glob("*.md")):
                metadata, body = parseFrontmatter(path.read_text(encoding="utf-8"))
                summary = _firstSummaryLine(body)
                pages.append((domain, pageType, path, metadata, summary))
    return pages


def _firstSummaryLine(body: str) -> str:
    for line in body.splitlines():
        stripped = line.strip().lstrip("- ").strip()
        if stripped and not stripped.startswith("#"):
            stripped = re.sub(r"\[\[[^\]]+\]\]", "", stripped)
            stripped = re.sub(r"\[[^\]]+\]\([^)]+\)", "", stripped)
            stripped = re.sub(r"\[source:\s*[^\]]+\]", "", stripped)
            stripped = re.sub(r"\s+", " ", stripped).strip()
            return stripped[:160]
    return ""


def _domainLabel(domain: str) -> str:
    if domain == "general":
        return "通用"
    return domain


def _domainDescription(domain: str, sections: dict[str, list[str]]) -> str:
    if domain == "general":
        return "承接尚未形成稳定领域归属的知识；当出现高密度关联后再迁移到专属领域。"
    if domain == "agent":
        return "面向 Agent、LLM、检索增强与自动化推理相关知识。"
    if domain == "gameMod":
        return "面向游戏 Mod 开发相关知识（框架、依赖、打包与运行链路）。"
    sourceCount = len(sections.get(INDEX_SECTIONS["source"], []))
    return f"该领域当前包含 {sourceCount} 个来源页，建议围绕高频主题持续补全。"


def rebuildIndex(paths: KBPaths) -> None:
    sectionsByDomain: dict[str, dict[str, list[str]]] = {
        domain: {label: [] for label in INDEX_SECTIONS.values()}
        for domain in paths.listDomains()
    }
    for domain, pageType, path, metadata, summary in iterPages(paths):
        section = INDEX_SECTIONS[pageType]
        slug = path.stem
        link = f"[[{domain}/{path.parent.name}/{slug}]]"
        title = str(metadata.get("title", slug))
        note = summary or title
        sectionsByDomain.setdefault(domain, {label: [] for label in INDEX_SECTIONS.values()})
        sectionsByDomain[domain][section].append(f"- {link} - {note}")

    # 1) 语义化根Hub：知识库总览（主入口）
    rootHubLines = ["# 知识库总览", "", "## 作用", "- 作为全库导航页，仅维护稳定结构，不维护事件流。", "- 更新事件统一记录在 [[log]]。", "", "## 领域导航"]
    for domain in paths.listDomains():
        rootHubLines.append(f"- [[{domain}/{paths.domainHub(domain).stem}]] - {_domainLabel(domain)}")
    rootHubLines.append("")
    atomicWrite(paths.rootHub, "\n".join(rootHubLines).rstrip() + "\n")

    # 2) 仅保留领域 Hub，不再生成兼容 index
    for domain in paths.listDomains():
        sections = sectionsByDomain.get(domain, {label: [] for label in INDEX_SECTIONS.values()})
        hubStem = paths.domainHub(domain).stem
        lines = [
            f"# {hubStem}",
            "",
            "## 作用",
            f"- 该页是 `{domain}` 领域的结构化目录，不承载事件流。",
            f"- {_domainDescription(domain, sections)}",
            "",
            "## 边界",
            "- 纳入：与本领域核心术语和链接密度显著相关的页面。",
            "- 排除：仅偶发提及、缺少稳定关联链路的页面（优先留在 general）。",
            "",
        ]
        for pageType, sectionName in INDEX_SECTIONS.items():
            folderName = PAGE_DIRS[pageType]
            lines.append(f"## {sectionName}")
            entries = sections.get(sectionName, [])
            lines.extend(entries or ["- (empty)"])
            if folderName == "sources":
                lines.append("")
        atomicWrite(paths.domainHub(domain), "\n".join(lines).rstrip() + "\n")

    # 清理旧版 index 文件，避免关系图再次出现 index 节点
    if paths.index.exists():
        paths.index.unlink()
    for domain in paths.listDomains():
        legacyDomainIndex = paths.domainIndex(domain)
        if legacyDomainIndex.exists():
            legacyDomainIndex.unlink()
