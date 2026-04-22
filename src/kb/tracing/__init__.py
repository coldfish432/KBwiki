"""src/kb/tracing/__init__.py
----------------------------------------
模块用途：包级入口与对外导出控制。
主要职责：
    1. 聚合子模块公开符号，降低调用方导入复杂度。
    2. 作为包边界，避免外部直接依赖内部实现细节。
输入输出：输入：无。输出：受控导出集合（如 __all__）。
边界约束：新增公共能力时同步更新导出，避免命名空间污染。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from .diffReport import collectChangedFiles
from .runReport import buildRunReport, writeRunReport
from .sourceTrace import hasSourceTrace

__all__ = ["buildRunReport", "collectChangedFiles", "hasSourceTrace", "writeRunReport"]
