"""scripts/kbWatch.py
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
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kb.orchestrator import IngestOrchestrator
from kb.orchestrator.sourceWatcher import SourceWatcher
from kb.orchestrator.taskRunner import buildRunner


def main() -> int:
    parser = argparse.ArgumentParser(description="Watch raw directories and auto-run ingest tasks.")
    parser.add_argument(
        "--watch-dir",
        action="append",
        dest="watchDirs",
        help="Directory to watch. Can be passed multiple times. Defaults to raw/articles, raw/notes, raw/papers.",
    )
    parser.add_argument("--runner", choices=["mock", "dryRun", "local"], default="local")
    parser.add_argument("--command", nargs="*", help="Optional external command for the local runner.")
    parser.add_argument("--interval", type=float, default=5.0, help="Polling interval in seconds.")
    parser.add_argument(
        "--settle-scans",
        type=int,
        default=2,
        help="Number of unchanged scans required before a file is ingested.",
    )
    args = parser.parse_args()

    watchDirs = args.watchDirs or ["raw/articles", "raw/notes", "raw/papers"]
    watcher = SourceWatcher(ROOT, [Path(item) for item in watchDirs], settleScans=args.settle_scans)
    orchestrator = IngestOrchestrator(ROOT, buildRunner(args.runner, command=args.command))

    print("Watching raw directories:")
    for item in watchDirs:
        print(f"- {item}")
    print(f"runner: {args.runner}")
    print("Press Ctrl+C to stop.")

    try:
        while True:
            pending = watcher.scanPendingSources()
            if pending:
                for source in pending:
                    task = orchestrator.createIngestTask(source)
                    task = orchestrator.runIngestTask(task)
                    print(f"{task.taskId}: {task.status}")
                    if task.reportPath:
                        print(f"report: {task.reportPath}")
                    if task.errorMessage:
                        print(f"error: {task.errorMessage}")
            time.sleep(max(0.5, args.interval))
    except KeyboardInterrupt:
        print("Stopped watcher.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
