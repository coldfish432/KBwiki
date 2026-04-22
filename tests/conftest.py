from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kb.paths import KBPaths


@pytest.fixture
def repoRoot(tmp_path: Path) -> Path:
    tmpPath = tmp_path
    paths = KBPaths(tmpPath)
    paths.ensure()
    paths.index.write_text("# 知识库索引\n", encoding="utf-8")
    paths.log.write_text("# 知识库日志\n", encoding="utf-8")
    paths.overview.write_text(
        "---\n"
        "type: analysis\n"
        "title: Overview\n"
        "createdAt: 2026-04-19T00:00:00+00:00\n"
        "updatedAt: 2026-04-19T00:00:00+00:00\n"
        "tags: [overview]\n"
        "---\n\n"
        "# Overview\n",
        encoding="utf-8",
    )
    return tmpPath
