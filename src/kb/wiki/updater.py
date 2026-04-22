"""src/kb/wiki/updater.py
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

from kb.models import PageRecord
from kb.paths import KBPaths
from kb.utils.files import atomicWrite
from kb.utils.markdown import parseFrontmatter
from kb.utils.timestamps import utcNowIso, utcNowLog
from kb.wiki.pageTypes import PAGE_DIRS
from kb.wiki.renderer import renderPage


def pagePath(paths: KBPaths, pageType: str, slug: str, domain: str = "general") -> Path:
    return paths.pageDir(domain, pageType) / f"{slug}.md"


def readExistingPage(path: Path) -> dict[str, object] | None:
    if not path.exists():
        return None
    metadata, _ = parseFrontmatter(path.read_text(encoding="utf-8"))
    return metadata


def upsertPage(paths: KBPaths, page: PageRecord) -> tuple[Path, bool]:
    target = pagePath(paths, page.pageType, page.slug, page.domain)
    existing = readExistingPage(target)
    if existing and "createdAt" in existing:
        page.createdAt = str(existing["createdAt"])
        page.updatedAt = utcNowIso()
    atomicWrite(target, renderPage(page))
    return target, existing is None


def appendLogEvent(paths: KBPaths, eventType: str, subject: str, created: list[str], updated: list[str]) -> None:
    lines = [f"## [{utcNowLog()}] {eventType} | {subject}"]
    lines.extend(f"- created: {item}" for item in created)
    lines.extend(f"- updated: {item}" for item in updated)
    lines.append("")
    content = paths.log.read_text(encoding="utf-8") if paths.log.exists() else "# 知识库日志\n\n"
    atomicWrite(paths.log, content.rstrip() + "\n\n" + "\n".join(lines))
