"""src/kb/parsers/webclipParser.py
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

from kb.models import SourceDocument
from kb.parsers.markitdownParser import parseWithMarkItDown


def parseWebclip(path: Path) -> SourceDocument:
    document = parseWithMarkItDown(path)
    return document.model_copy(update={"contentType": "webclip"})
