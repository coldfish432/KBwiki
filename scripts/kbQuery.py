"""scripts/kbQuery.py
----------------------------------------
模块用途：命令行脚本入口，封装单一运维/业务动作。
主要职责：
    1. 解析参数并调用 src/kb 对应操作层接口。
    2. 输出可读执行结果，便于手工与自动化调用。
输入输出：输入：CLI 参数与仓库上下文。输出：终端日志与退出码。
边界约束：保持薄入口，不在脚本层堆积业务逻辑。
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
    parser.add_argument("--question", required=True)
    parser.add_argument("--top-k", dest="topK", type=int, default=5)
    parser.add_argument("--save", choices=["analysis", "comparison"])
    args = parser.parse_args()
    result = runQuery(ROOT, args.question, topK=args.topK, save=args.save)
    print(result.answerMarkdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
