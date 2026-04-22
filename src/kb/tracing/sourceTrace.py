"""src/kb/tracing/sourceTrace.py
----------------------------------------
模块用途：运行追踪与差异报告层，用于审计与回溯。
主要职责：
    1. 采集本轮变更清单、来源链路与摘要。
    2. 输出可读报告或结构化追踪数据。
输入输出：输入：执行前后快照、变更集。输出：报告文件与统计结果。
边界约束：追踪结果应可复现，禁止依赖不稳定随机顺序。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from kb.utils.markdown import extractSourceRefs


def hasSourceTrace(text: str) -> bool:
    return bool(extractSourceRefs(text))
