"""scripts/registerObsidianVault.py
----------------------------------------
模块用途：项目业务实现模块。
主要职责：
    1. 承载当前子系统的核心逻辑与可复用函数。
    2. 为脚本层或服务层提供稳定调用接口。
输入输出：输入：函数参数、配置或文件上下文。输出：结构化结果或受控文件写入。
边界约束：优先保证可追踪与可回滚，避免隐式副作用。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


def registerVault(vaultPath: Path) -> str:
    vaultPath = vaultPath.resolve()
    vaultId = hashlib.md5(str(vaultPath).lower().encode("utf-8")).hexdigest()[:16]
    payload = {
        "path": str(vaultPath),
        "ts": 1776656481937,
        "open": True,
    }

    appData = Path(os.environ["APPDATA"])
    stateFiles = [
        appData / "Obsidian" / "obsidian.json",
        appData / "obsidian" / "obsidian.json",
    ]
    for statePath in stateFiles:
        statePath.parent.mkdir(parents=True, exist_ok=True)
        if statePath.exists():
            try:
                data = json.loads(statePath.read_text(encoding="utf-8-sig"))
            except Exception:
                data = {}
        else:
            data = {}
        vaults = data.setdefault("vaults", {})

        existingId = None
        for key, value in vaults.items():
            if value.get("path") == str(vaultPath):
                existingId = key
                break
        if existingId is not None:
            vaults[existingId]["open"] = True
            vaults[existingId]["path"] = str(vaultPath)
        else:
            vaults[vaultId] = payload
        statePath.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return vaultId


if __name__ == "__main__":
    vaultPath = Path(__file__).resolve().parents[1] / "wiki"
    vaultId = registerVault(vaultPath)
    print(vaultId)
