"""
scripts/fixChineseHeaders.py
----------------------------------------
批量替换 Python 文件顶部的重复模板注释，生成按模块职责定制的中文代码头。

使用方式：
    python scripts/fixChineseHeaders.py

默认处理目录：
    - src/
    - scripts/
"""

from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TARGET_ROOTS = [ROOT / "src", ROOT / "scripts"]

REPEATED_SNIPPETS = (
    "模块用途：知识库系统的业务实现文件。",
    "妯″潡鐢ㄩ€旓細",
    "主要职责：",
    "维护建议：",
)


def _moduleSummary(relPath: str) -> tuple[str, list[str], str, str]:
    """返回模块说明四元组：用途、职责列表、输入输出说明、边界说明。"""
    parts = relPath.split("/")
    stem = Path(relPath).stem

    if relPath.endswith("/__init__.py"):
        return (
            "包级入口与对外导出控制。",
            [
                "聚合子模块公开符号，降低调用方导入复杂度。",
                "作为包边界，避免外部直接依赖内部实现细节。",
            ],
            "输入：无。输出：受控导出集合（如 __all__）。",
            "新增公共能力时同步更新导出，避免命名空间污染。",
        )

    if "orchestrator" in parts:
        return (
            "编排层实现，负责任务生命周期与写入事务协调。",
            [
                "组织 ingest / restructure / rollback 等多阶段流程。",
                "管理任务状态迁移、失败回滚与运行追踪。",
            ],
            "输入：任务文件、路径上下文、外部执行结果。输出：任务状态与落盘副作用。",
            "保证幂等、可回滚，禁止越权写入 raw 原始目录。",
        )

    if "parsers" in parts:
        return (
            "原始内容解析层，将输入材料统一转换为可消费结构。",
            [
                "识别文件类型并提取正文、标题及元信息。",
                "向上游提供稳定的 SourceDocument/文本结果。",
            ],
            "输入：文件路径或原始文本。输出：标准化解析结果。",
            "解析异常需显式抛错或返回失败态，不静默吞错。",
        )

    if "operations" in parts:
        return (
            "业务操作层，对外暴露 ingest/query/lint/restructure 入口。",
            [
                "封装跨模块调用顺序，减少脚本层耦合。",
                "返回结构化结果供 CLI、Bridge 与测试复用。",
            ],
            "输入：运行参数、仓库路径、任务上下文。输出：操作结果对象与产物路径。",
            "保持接口稳定；变更时同步更新调用脚本与测试。",
        )

    if "tasks" in parts:
        return (
            "任务文件模型与读写层，实现 pending/running/completed 流转。",
            [
                "定义任务数据结构与序列化规则。",
                "提供任务文件加载、写入与状态迁移能力。",
            ],
            "输入：任务 markdown/json 文本。输出：任务模型或状态文件。",
            "写入需原子化并保留可追踪字段（时间戳、状态、来源）。",
        )

    if "wiki" in parts:
        return (
            "Wiki 页面生成与维护层，负责渲染、链接与索引更新。",
            [
                "根据 PageRecord 生成标准化页面内容。",
                "维护跨页链接关系与目录索引一致性。",
            ],
            "输入：页面记录与模板参数。输出：wiki/*.md 文件更新。",
            "避免破坏既有链接；更新后保证引用可解析。",
        )

    if "tracing" in parts:
        return (
            "运行追踪与差异报告层，用于审计与回溯。",
            [
                "采集本轮变更清单、来源链路与摘要。",
                "输出可读报告或结构化追踪数据。",
            ],
            "输入：执行前后快照、变更集。输出：报告文件与统计结果。",
            "追踪结果应可复现，禁止依赖不稳定随机顺序。",
        )

    if "restructure" in parts:
        return (
            "知识结构整理层，执行聚类、评分与重构决策。",
            [
                "计算簇级指标（规模、密度、跨簇边等）。",
                "为主题拆分/合并提供高置信度候选依据。",
            ],
            "输入：现有 wiki 图结构与页面元信息。输出：候选主题与重构计划。",
            "默认保守策略：低置信度候选只记录，不直接落盘合并。",
        )

    if "llm" in parts:
        return (
            "LLM 抽象与提供方适配层，统一模型调用接口。",
            [
                "定义基础协议，屏蔽不同后端调用差异。",
                "提供 provider 级封装与异常处理。",
            ],
            "输入：prompt、上下文、运行配置。输出：模型响应文本或结构化结果。",
            "调用失败需可定位；不要在底层吞掉关键错误。",
        )

    if "bridge" in parts:
        return (
            "Bridge 服务层，连接 Obsidian 插件与本地任务系统。",
            [
                "处理导入请求、任务投递、状态查询与重启控制。",
                "对外提供稳定的文件/命令接口给前端插件。",
            ],
            "输入：插件侧请求与任务参数。输出：状态响应、任务文件与日志。",
            "保证并发安全，避免任务文件竞争写入。",
        )

    if stem == "models":
        return (
            "全局数据模型定义，集中声明跨模块共享的数据结构。",
            [
                "定义 Source/Task/Page/Query 等核心模型。",
                "通过类型约束提升边界校验与可维护性。",
            ],
            "输入：业务层传入字段。输出：类型安全的数据对象。",
            "字段变更需评估序列化兼容性并同步测试。",
        )

    if stem == "paths":
        return (
            "仓库路径约定与目录定位工具，统一管理项目内路径。",
            [
                "集中定义 raw/wiki/tasks/outputs 等目录规则。",
                "提供 domain/pageType 级路径推导函数。",
            ],
            "输入：repoRoot、domain、pageType。输出：Path 对象集合。",
            "避免硬编码散落；新增目录规则需在此集中维护。",
        )

    if stem == "config":
        return (
            "运行配置模型与加载入口，聚合环境变量和默认值。",
            [
                "定义 Settings 字段与类型约束。",
                "提供统一配置加载函数，供脚本与服务复用。",
            ],
            "输入：环境变量、可选 repoRoot。输出：Settings 实例。",
            "新增配置项需同步文档与 .env 示例。",
        )

    if stem.startswith("kb"):
        return (
            "命令行脚本入口，封装单一运维/业务动作。",
            [
                "解析参数并调用 src/kb 对应操作层接口。",
                "输出可读执行结果，便于手工与自动化调用。",
            ],
            "输入：CLI 参数与仓库上下文。输出：终端日志与退出码。",
            "保持薄入口，不在脚本层堆积业务逻辑。",
        )

    return (
        "项目业务实现模块。",
        [
            "承载当前子系统的核心逻辑与可复用函数。",
            "为脚本层或服务层提供稳定调用接口。",
        ],
        "输入：函数参数、配置或文件上下文。输出：结构化结果或受控文件写入。",
        "优先保证可追踪与可回滚，避免隐式副作用。",
    )


def _buildDoc(relPath: str) -> str:
    purpose, responsibilities, ioInfo, boundary = _moduleSummary(relPath)
    return (
        f"{relPath}\n"
        "----------------------------------------\n"
        f"模块用途：{purpose}\n"
        "主要职责：\n"
        f"    1. {responsibilities[0]}\n"
        f"    2. {responsibilities[1]}\n"
        f"输入输出：{ioInfo}\n"
        f"边界约束：{boundary}\n"
        "维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"
    )


def _findDocstringRange(text: str, docstring: str) -> tuple[int, int] | None:
    quote = '"""'
    start = text.find(quote)
    if start < 0:
        return None
    end = text.find(quote, start + 3)
    if end < 0:
        return None
    end += 3
    # 只在首个字符串与 AST 首节点一致时替换，避免误替换后续字符串。
    candidate = text[start + 3 : end - 3]
    if candidate != docstring:
        return None
    return start, end


def _shouldReplace(current: str) -> bool:
    if "?" in current:
        return True
    return any(snippet in current for snippet in REPEATED_SNIPPETS)


def replaceDocstring(path: Path) -> bool:
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        module = ast.parse(text)
    except Exception:
        return False
    if not module.body:
        return False
    first = module.body[0]
    if not (
        isinstance(first, ast.Expr)
        and isinstance(getattr(first, "value", None), ast.Constant)
        and isinstance(first.value.value, str)
    ):
        return False

    current = first.value.value
    if not _shouldReplace(current):
        return False

    found = _findDocstringRange(text, current)
    if found is None:
        return False
    start, end = found

    relPath = path.relative_to(ROOT).as_posix()
    newDoc = f'"""{_buildDoc(relPath)}"""\n\n'
    newText = text[:start] + newDoc + text[end:]
    path.write_text(newText, encoding="utf-8")
    return True


def main() -> int:
    changed: list[str] = []
    for base in TARGET_ROOTS:
        if not base.exists():
            continue
        for filePath in sorted(base.rglob("*.py")):
            if replaceDocstring(filePath):
                changed.append(filePath.relative_to(ROOT).as_posix())
    print(f"fixed: {len(changed)}")
    for item in changed:
        print(item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
