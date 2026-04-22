from __future__ import annotations

import importlib.util
from pathlib import Path

from kb.paths import KBPaths


def _loadBridgeScript():
    scriptPath = Path(__file__).resolve().parents[1] / "scripts" / "kbBridge.py"
    spec = importlib.util.spec_from_file_location("kbBridgeScript", scriptPath)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bridgeInstanceLockRejectsSecondHolder(repoRoot: Path) -> None:
    module = _loadBridgeScript()
    lockPath = KBPaths(repoRoot).outputBridge / "bridge.lock"

    first = module.BridgeInstanceLock(lockPath)
    second = module.BridgeInstanceLock(lockPath)

    try:
        assert first.acquire() is True
        assert second.acquire() is False
    finally:
        second.release()
        first.release()
