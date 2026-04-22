"""scripts/runCodexTask.py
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

from kb.orchestrator.taskRunner import buildRunner
from kb.tasks import loadTask


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a Codex task through a runner adapter.")
    parser.add_argument("--task", required=True, help="Path to the task markdown file.")
    parser.add_argument("--runner", choices=["mock", "dryRun", "local"], default="mock")
    parser.add_argument("--command", nargs="*", help="Custom local runner command.")
    args = parser.parse_args()

    task = loadTask(Path(args.task))
    runner = buildRunner(args.runner, command=args.command)
    result = runner.runTask(ROOT, task)
    print(result.message)
    for item in result.changedFiles:
        print(item)
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
