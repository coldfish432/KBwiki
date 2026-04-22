"""
src/kb/orchestrator/rollback.py
-----------------------------------------
提供任务执行失败时的回滚能力：对 wiki 受管文件做快照与恢复。

核心思想：
    - 执行前对“受管文件集合”做全文快照；
    - 执行失败后按快照恢复文件内容，并删除快照中不存在的新文件；
    - 仅回滚 wiki 相关受管文件，不触碰 raw 原始输入。

受管范围：
    1. 各领域页面目录（sources/topics/concepts/entities/comparisons/analyses）。
    2. 兼容旧目录（wiki/sources 等 legacy 路径）。
    3. 总览与日志文件（rootHub、domainHub、log 及 legacy index）。
"""



from __future__ import annotations

from pathlib import Path

from kb.paths import KBPaths


def _managedFiles(paths: KBPaths) -> list[Path]:
    """收集当前仓库中需要参与回滚管理的文件列表。"""
    files: list[Path] = []
    for base in paths.iterDomainPageDirs():
        if base.exists():
            files.extend(base.glob("*.md"))
    for legacy in (
        paths.repoRoot / "wiki" / "sources",
        paths.repoRoot / "wiki" / "topics",
        paths.repoRoot / "wiki" / "concepts",
        paths.repoRoot / "wiki" / "entities",
        paths.repoRoot / "wiki" / "comparisons",
        paths.repoRoot / "wiki" / "analyses",
    ):
        if legacy.exists():
            files.extend(legacy.glob("*.md"))
    for path in [
        paths.index,
        paths.rootHub,
        paths.log,
        *(paths.domainIndex(domain) for domain in paths.listDomains()),
        *(paths.domainHub(domain) for domain in paths.listDomains()),
    ]:
        if path.exists():
            files.append(path)
    return files


def snapshotFiles(paths: KBPaths) -> dict[str, str]:
    """读取受管文件全文并构建快照映射。"""
    snapshot: dict[str, str] = {}
    for path in _managedFiles(paths):
        snapshot[path.relative_to(paths.repoRoot).as_posix()] = path.read_text(encoding="utf-8")
    return snapshot


def restoreSnapshot(paths: KBPaths, snapshot: dict[str, str]) -> None:
    """按快照恢复受管文件状态。

    恢复规则：
        1. 若文件当前存在但不在快照中，视为执行中新建文件，删除。
        2. 若文件在快照中，按快照内容重写恢复。
    """
    for path in _managedFiles(paths):
        relative = path.relative_to(paths.repoRoot).as_posix()
        if relative not in snapshot:
            path.unlink()
    for relative, content in snapshot.items():
        target = paths.repoRoot / relative
        if relative.startswith("wiki/"):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
