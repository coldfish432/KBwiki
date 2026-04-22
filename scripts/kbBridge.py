"""scripts/kbBridge.py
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
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kb.bridge import KbBridgeHttpServer
from kb.paths import KBPaths


class BridgeInstanceLock:
    def __init__(self, lockPath: Path) -> None:
        self.lockPath = lockPath
        self.handle = None

    def acquire(self) -> bool:
        self.lockPath.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                fd = os.open(self.lockPath, os.O_CREAT | os.O_EXCL | os.O_RDWR)
            except FileExistsError:
                if not self._clearStaleLock():
                    return False
                continue
            self.handle = os.fdopen(fd, "w+", encoding="utf-8")
            self.handle.write(f"{os.getpid()}\n{Path.cwd()}\n")
            self.handle.flush()
            return True
        return False

    def release(self) -> None:
        handle = self.handle
        self.handle = None
        if not handle:
            return
        try:
            handle.close()
        finally:
            try:
                self.lockPath.unlink()
            except FileNotFoundError:
                pass

    def _clearStaleLock(self) -> bool:
        try:
            lines = self.lockPath.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return True
        except OSError:
            return False
        if not lines:
            try:
                self.lockPath.unlink()
                return True
            except OSError:
                return False
        try:
            pid = int(lines[0].strip())
        except ValueError:
            try:
                self.lockPath.unlink()
                return True
            except OSError:
                return False
        if self._pidIsAlive(pid):
            return False
        try:
            self.lockPath.unlink()
            return True
        except OSError:
            return False

    def _pidIsAlive(self, pid: int) -> bool:
        if pid <= 0:
            return False
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the local HTTP bridge for the Obsidian plugin.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--runner", choices=["mock", "dryRun", "local"], default="local")
    parser.add_argument("--command", nargs="*", help="Optional external command for the local runner.")
    args = parser.parse_args()

    lock = BridgeInstanceLock(KBPaths(ROOT).outputBridge / "bridge.lock")
    if not lock.acquire():
        print("KB bridge is already running for this repository.")
        return 0

    server = KbBridgeHttpServer((args.host, args.port), ROOT, runnerName=args.runner, command=args.command)
    print(f"KB bridge listening on http://{args.host}:{args.port} with runner={args.runner}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping KB bridge.")
    finally:
        server.server_close()
        lock.release()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
