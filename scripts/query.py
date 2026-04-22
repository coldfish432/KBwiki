"""scripts/query.py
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

from kb.operations import runQuery


def main() -> int:
    parser = argparse.ArgumentParser(description="Query the wiki.")
    parser.add_argument("--question", required=True, help="Question to answer from the wiki.")
    parser.add_argument("--top-k", dest="topK", type=int, default=5, help="Number of candidate pages to consider.")
    parser.add_argument("--save", choices=["analysis", "comparison"], help="Persist the answer to the wiki.")
    args = parser.parse_args()

    repoRoot = ROOT
    result = runQuery(repoRoot, args.question, topK=args.topK, save=args.save)
    print(result.answerMarkdown)
    if result.contextPages:
        print("Context pages:")
        for item in result.contextPages:
            print(f"- {item}")
    if result.savedPage:
        print(f"Saved page: {result.savedPage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
