"""scripts/kbIngest.py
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

from kb.orchestrator import IngestOrchestrator
from kb.orchestrator.taskRunner import buildRunner


def main() -> int:
    parser = argparse.ArgumentParser(description="Create and run Codex ingest tasks.")
    parser.add_argument("--source", help="Single raw source path to ingest.")
    parser.add_argument("--runner", choices=["mock", "dryRun", "local"], default="mock")
    parser.add_argument("--command", nargs="*", help="Optional external command for the local runner.")
    args = parser.parse_args()

    orchestrator = IngestOrchestrator(ROOT, buildRunner(args.runner, command=args.command))
    sources = [Path(args.source)] if args.source else orchestrator.detectNewSources()
    if not sources:
        print("No new sources detected.")
        return 0

    exitCode = 0
    for source in sources:
        rawPath = source if source.is_absolute() else ROOT / source
        task = orchestrator.createIngestTask(rawPath)
        task = orchestrator.runIngestTask(task)
        print(f"{task.taskId}: {task.status}")
        if task.reportPath:
            print(f"report: {task.reportPath}")
        if task.errorMessage:
            print(f"error: {task.errorMessage}")
        exitCode = 0 if task.status == "completed" else 1
    return exitCode


if __name__ == "__main__":
    raise SystemExit(main())
