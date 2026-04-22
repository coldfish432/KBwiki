from __future__ import annotations

from pathlib import Path

from kb.utils import files as filesModule


def test_replaceFileRetriesTransientWindowsSharingViolation(monkeypatch, tmp_path: Path) -> None:
    source = tmp_path / "from.txt"
    target = tmp_path / "to.txt"
    source.write_text("new", encoding="utf-8")
    target.write_text("old", encoding="utf-8")

    attempts = {"count": 0}
    originalReplace = Path.replace

    def flakyReplace(self: Path, destination: Path) -> Path:
        attempts["count"] += 1
        if attempts["count"] < 3:
            error = PermissionError("busy")
            error.winerror = 32
            raise error
        return originalReplace(self, destination)

    monkeypatch.setattr(Path, "replace", flakyReplace)

    filesModule.replaceFile(source, target)

    assert attempts["count"] == 3
    assert target.read_text(encoding="utf-8") == "new"
