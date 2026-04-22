"""src/kb/utils/slug.py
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
import unicodedata


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    parts = [part.lower() for part in re.findall(r"[a-zA-Z0-9]+", normalized)]
    if not parts:
        return "untitled"
    head, *tail = parts
    return head + "".join(part[:1].upper() + part[1:] for part in tail)


def pageNameSlug(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    parts = re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", normalized)
    if not parts:
        return "未命名"
    return "".join(parts)
