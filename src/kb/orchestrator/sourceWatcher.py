"""
src/kb/orchestrator/sourceWatcher.py
----------------------------------------
源文件观察器：扫描导入目录并识别“可稳定入队”的 raw 文件。

设计目标：
    1. 支持多目录监听（articles/notes/papers 等）。
    2. 通过“连续多次扫描大小不变”判断文件已经写入完成。
    3. 跳过已入库文件，避免重复触发 ingest。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from kb.paths import KBPaths
from kb.utils.slug import slugify


SUPPORTED_SOURCE_SUFFIXES = {
    ".md",
    ".txt",
    ".pdf",
    ".docx",
    ".pptx",
    ".xlsx",
    ".xls",
    ".eml",
    ".html",
    ".htm",
    ".wav",
    ".mp3",
    ".m4a",
    ".mp4",
    ".flac",
    ".aiff",
    ".url",
}


@dataclass
class FileObservation:
    """单个文件的扫描观测状态。"""

    size: int
    stableScans: int


class SourceWatcher:
    """文件观察器：维护扫描状态并产出“待处理文件”列表。"""

    def __init__(self, repoRoot: Path, watchDirs: list[Path], settleScans: int = 2) -> None:
        """初始化观察器。

        Args:
            repoRoot: 仓库根目录。
            watchDirs: 监听目录列表；相对路径会自动拼到 repoRoot。
            settleScans: 判定“文件稳定”的最小连续扫描次数。
        """
        self.repoRoot = repoRoot
        self.paths = KBPaths(repoRoot)
        self.watchDirs = [path if path.is_absolute() else repoRoot / path for path in watchDirs]
        self.settleScans = max(1, settleScans)
        self._observations: dict[Path, FileObservation] = {}

    def scanPendingSources(self) -> list[Path]:
        """扫描并返回可入队的源文件。

        判定条件：
            1. 后缀在支持列表内。
            2. 当前 slug 尚未入库（不存在对应 source 页面）。
            3. 文件大小在连续 `settleScans` 次扫描中保持不变。
        """
        nextObservations: dict[Path, FileObservation] = {}
        pending: list[Path] = []
        for path in self._iterSupportedFiles():
            if self._alreadyIngested(path):
                continue
            size = path.stat().st_size
            previous = self._observations.get(path)
            stableScans = previous.stableScans + 1 if previous and previous.size == size else 1
            nextObservations[path] = FileObservation(size=size, stableScans=stableScans)
            if stableScans >= self.settleScans:
                pending.append(path)
        self._observations = nextObservations
        return pending

    def _iterSupportedFiles(self) -> list[Path]:
        """遍历监听目录，收集符合后缀白名单的文件。"""
        candidates: list[Path] = []
        for base in self.watchDirs:
            if not base.exists():
                continue
            for path in sorted(base.rglob("*")):
                if not path.is_file():
                    continue
                if path.suffix.lower() not in SUPPORTED_SOURCE_SUFFIXES:
                    continue
                candidates.append(path)
        return candidates

    def _alreadyIngested(self, path: Path) -> bool:
        """判断文件是否已入库（按 stem->slug 对应 source 页）。"""
        return self.paths.findSourcePage(slugify(path.stem)) is not None
