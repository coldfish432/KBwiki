"""scripts/ingest.py
----------------------------------------
模块用途：项目业务实现模块。
主要职责：
    1. 承载当前子系统的核心逻辑与可复用函数。
    2. 为脚本层或服务层提供稳定调用接口。
输入输出：输入：函数参数、配置或文件上下文。输出：结构化结果或受控文件写入。
边界约束：优先保证可追踪与可回滚，避免隐式副作用。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kb.operations import ingestSource


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest a raw source into the wiki.")
    parser.add_argument("--source", required=True, help="Path to a raw source file.")
    parser.add_argument("--dry-run", dest="dryRun", action="store_true", help="Show touched pages without writing files.")
    parser.add_argument("--no-llm", dest="noLlm", action="store_true", help="Run deterministic fallback extraction only.")
    parser.add_argument(
        "--persist-analysis-page",
        dest="persistAnalysisPage",
        action="store_true",
        help="Persist an ingest analysis page under wiki/analyses.",
    )
    args = parser.parse_args()

    repoRoot = ROOT
    result = ingestSource(
        repoRoot,
        Path(args.source),
        dryRun=args.dryRun,
        noLlm=args.noLlm,
        persistAnalysisPage=args.persistAnalysisPage,
    )
    print(f"source slug: {result.sourceSlug}")
    print("created pages:")
    for item in result.createdPages:
        print(f"- {item}")
    print("updated pages:")
    for item in result.updatedPages:
        print(f"- {item}")
    print("failed pages:")
    for item in result.failedPages:
        print(f"- {item}")
    if args.dryRun:
        print("touched pages:")
        for item in result.touchedPages:
            print(f"- {item}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
