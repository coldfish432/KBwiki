"""src/kb/tasks/taskModels.py
----------------------------------------
模块用途：任务文件模型与读写层，实现 pending/running/completed 流转。
主要职责：
    1. 定义任务数据结构与序列化规则。
    2. 提供任务文件加载、写入与状态迁移能力。
输入输出：输入：任务 markdown/json 文本。输出：任务模型或状态文件。
边界约束：写入需原子化并保留可追踪字段（时间戳、状态、来源）。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path

from kb.models import TaskRecord
from kb.utils.slug import slugify
from kb.utils.timestamps import utcNowIso


def buildIngestTask(rawPath: Path, domain: str = "general") -> TaskRecord:
    sourceSlug = slugify(rawPath.stem)
    createdAt = utcNowIso()
    safeTimestamp = createdAt.replace(":", "-")
    taskId = f"ingest__{sourceSlug}__{safeTimestamp}"
    domainPrefix = f"wiki/{domain}/"
    return TaskRecord(
        taskId=taskId,
        taskType="ingest",
        sourceSlug=sourceSlug,
        rawPath=rawPath.as_posix(),
        domain=domain,
        createdAt=createdAt,
        goal="Read the raw source and update the knowledge wiki.",
        allowedReadPaths=[
            rawPath.as_posix(),
            "wiki/",
            "schemas/AGENTS.md",
            "schemas/page_schemas/",
        ],
        allowedWritePaths=[
            f"{domainPrefix}sources/",
            f"{domainPrefix}topics/",
            f"{domainPrefix}concepts/",
            f"{domainPrefix}entities/",
            f"{domainPrefix}analyses/",
            f"{domainPrefix}comparisons/",
            f"{domainPrefix}{domain}领域总览.md",
            "wiki/知识库总览.md",
            "wiki/log.md",
        ],
        requiredOutputs=[
            "Create or update the source page.",
            "Update related topic/concept/entity pages if justified by the source.",
            "Update the domain hub page.",
            "Update wiki/知识库总览.md.",
            "Append a log entry to wiki/log.md.",
        ],
        constraints=[
            "Do not modify raw files.",
            "Preserve existing valuable content unless contradicted.",
            "Prefer matching an existing domain; only use general when no existing domain clearly fits.",
            "Keep source trace for all major claims.",
            "Follow schemas/AGENTS.md exactly.",
        ],
        doneDefinition=[
            "All changed pages follow schema.",
            "Source page exists in the selected domain.",
            "Domain hub, root hub, and log are updated.",
            "No invalid wiki links introduced.",
        ],
    )


def buildRestructureTask(clusterCachePath: str | None = None) -> TaskRecord:
    createdAt = utcNowIso()
    safeTimestamp = createdAt.replace(":", "-")
    allowedReadPaths = [
        "wiki/",
        "schemas/AGENTS.md",
        "schemas/page_schemas/",
    ]
    if clusterCachePath:
        allowedReadPaths.append(clusterCachePath)

    return TaskRecord(
        taskId=f"restructure__wiki__{safeTimestamp}",
        taskType="restructure",
        sourceSlug="knowledgeStructure",
        rawPath="wiki/",
        domain="general",
        createdAt=createdAt,
        goal="Reorganize the knowledge wiki into stable domain partitions, reusing existing domain names whenever possible.",
        allowedReadPaths=allowedReadPaths,
        allowedWritePaths=[
            "wiki/",
        ],
        requiredOutputs=[
            "Read local cluster cache and list candidate clusters first (pageCount, densityStd, topKeywords, crossClusterRatio, confidence).",
            "Reuse existing domain names whenever possible.",
            "Only create a new domain when no existing domain clearly fits a stable cluster.",
            "For clusters rooted in general: if decision is eligible, extraction is mandatory (no skip).",
            "Only merge or migrate HIGH-confidence pages.",
            "Leave medium/low-confidence pages unchanged in place.",
            "Show the decision rule explicitly in root/domain hub pages: eligible=extract, observe/hold=stay.",
            "Rebuild wiki/知识库总览.md and all wiki/<domain>/<domain>领域总览.md files only (no index.md).",
            "Write merge/move/skip event stream into wiki/log.md.",
        ],
        constraints=[
            "Be conservative: prefer leaving ambiguous pages in general.",
            "Avoid renaming existing domains unless absolutely necessary.",
            "Do not create or update wiki/index.md or any wiki/<domain>/index.md file.",
            "Use confidence thresholds from local cache: create only when confidence >= 0.75 and pageCount >= 8 and densityStd >= 0.20.",
            "Avoid migrating already well-placed pages unless confidence is high.",
            "For general-cluster candidates marked eligible, skip is not allowed; must extract with traceable move/merge records.",
            "Merge must be lossless: preserve source information and traceability.",
            "Preserve valid wiki links and update moved links atomically.",
            "Follow schemas/AGENTS.md exactly.",
        ],
        doneDefinition=[
            "Root hub and domain hubs are updated.",
            "Root/domain hubs explicitly document decision rule: eligible=extract, observe/hold=stay.",
            "No legacy index.md files are created.",
            "No invalid wiki links are introduced.",
            "wiki/log.md records the restructure run.",
        ],
    )
