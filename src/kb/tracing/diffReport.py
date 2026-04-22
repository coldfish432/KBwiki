"""src/kb/tracing/diffReport.py
----------------------------------------
模块用途：运行追踪与差异报告层，用于审计与回溯。
主要职责：
    1. 采集本轮变更清单、来源链路与摘要。
    2. 输出可读报告或结构化追踪数据。
输入输出：输入：执行前后快照、变更集。输出：报告文件与统计结果。
边界约束：追踪结果应可复现，禁止依赖不稳定随机顺序。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

import hashlib
from pathlib import Path

from kb.paths import KBPaths


def _hashFile(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def buildWikiSnapshot(paths: KBPaths) -> dict[str, str]:
    snapshot: dict[str, str] = {}
    bases = list(paths.iterDomainPageDirs()) + [
        paths.repoRoot / "wiki" / "sources",
        paths.repoRoot / "wiki" / "topics",
        paths.repoRoot / "wiki" / "concepts",
        paths.repoRoot / "wiki" / "entities",
        paths.repoRoot / "wiki" / "comparisons",
        paths.repoRoot / "wiki" / "analyses",
    ]
    for base in bases:
        if not base.exists():
            continue
        for path in base.glob("*.md"):
            snapshot[path.relative_to(paths.repoRoot).as_posix()] = _hashFile(path)
    for path in [
        paths.index,
        paths.rootHub,
        paths.log,
        *(paths.domainIndex(domain) for domain in paths.listDomains()),
        *(paths.domainHub(domain) for domain in paths.listDomains()),
    ]:
        if path.exists():
            snapshot[path.relative_to(paths.repoRoot).as_posix()] = _hashFile(path)
    return snapshot


def collectChangedFiles(before: dict[str, str], after: dict[str, str]) -> list[str]:
    changed: set[str] = set()
    for key, value in after.items():
        if before.get(key) != value:
            changed.add(key)
    for key in before:
        if key not in after:
            changed.add(key)
    return sorted(changed)
