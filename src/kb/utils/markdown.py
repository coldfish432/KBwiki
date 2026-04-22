"""src/kb/utils/markdown.py
----------------------------------------
模块用途：项目业务实现模块。
主要职责：
    1. 承载当前子系统的核心逻辑与可复用函数。
    2. 为脚本层或服务层提供稳定调用接口。
输入输出：输入：函数参数、配置或文件上下文。输出：结构化结果或受控文件写入。
边界约束：优先保证可追踪与可回滚，避免隐式副作用。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

import re
from typing import Any

import yaml

WIKI_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
SOURCE_REF_RE = re.compile(r"\[source:\s*([^\]]+)\]")
MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")


def parseFrontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    metadata = yaml.safe_load(text[4:end]) or {}
    body = text[end + 5 :]
    return metadata, body.lstrip("\n")


def stripFrontmatter(text: str) -> str:
    return parseFrontmatter(text)[1]


def dumpFrontmatter(data: dict[str, Any]) -> str:
    return f"---\n{yaml.safe_dump(data, sort_keys=False, allow_unicode=True).strip()}\n---\n"


def extractWikiLinks(text: str) -> list[str]:
    return WIKI_LINK_RE.findall(text)


def extractSourceRefs(text: str) -> list[str]:
    return SOURCE_REF_RE.findall(text)


def extractMarkdownLinks(text: str) -> list[str]:
    return MARKDOWN_LINK_RE.findall(text)
