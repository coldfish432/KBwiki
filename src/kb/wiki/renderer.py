"""src/kb/wiki/renderer.py
----------------------------------------
模块用途：Wiki 页面生成与维护层，负责渲染、链接与索引更新。
主要职责：
    1. 根据 PageRecord 生成标准化页面内容。
    2. 维护跨页链接关系与目录索引一致性。
输入输出：输入：页面记录与模板参数。输出：wiki/*.md 文件更新。
边界约束：避免破坏既有链接；更新后保证引用可解析。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from kb.models import PageRecord
from kb.utils.markdown import dumpFrontmatter


def renderPage(page: PageRecord) -> str:
    metadata = {
        "type": page.pageType,
        "title": page.title,
        "domain": page.domain,
        "domainConfidence": page.domainConfidence,
        "domainSource": page.domainSource,
        "createdAt": page.createdAt,
        "updatedAt": page.updatedAt,
        "tags": page.tags,
    }
    if page.sourcePath:
        metadata["sourcePath"] = page.sourcePath
    if page.sourceCount is not None:
        metadata["sourceCount"] = page.sourceCount
    if page.relatedPages:
        metadata["relatedPages"] = page.relatedPages
    return f"{dumpFrontmatter(metadata)}\n{page.body.strip()}\n"
