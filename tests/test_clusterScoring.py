from __future__ import annotations

import json

from kb.paths import KBPaths
from kb.restructure import computeAndCacheClusterStats


def _makePage(paths: KBPaths, relRef: str, body: str) -> None:
    target = paths.repoRoot / "wiki" / f"{relRef}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "---\n"
        "type: topic\n"
        f"title: {target.stem}\n"
        "createdAt: 2026-04-21T00:00:00+00:00\n"
        "updatedAt: 2026-04-21T00:00:00+00:00\n"
        "tags: [topic]\n"
        "---\n\n"
        + body
        + "\n",
        encoding="utf-8",
    )


def test_computeAndCacheClusterStats_writesCache(repoRoot) -> None:
    paths = KBPaths(repoRoot)
    refs = [f"general/topics/topic{i}" for i in range(8)]
    sourceRef = "general/sources/sourceA"
    _makePage(paths, sourceRef, "# Source\n\n[source: sourceA]\n")
    for ref in refs:
        links = "\n".join(f"- [[{other}]]" for other in refs if other != ref)
        body = f"# Topic\n\n[source: sourceA]\n- [[{sourceRef}]]\n{links}\n"
        _makePage(paths, ref, body)

    cachePath = computeAndCacheClusterStats(repoRoot)
    assert cachePath.exists()
    payload = json.loads(cachePath.read_text(encoding="utf-8"))
    assert payload["clusterCount"] >= 1
    first = payload["clusters"][0]
    assert "confidence" in first
    assert "densityStd" in first
    assert "crossClusterRatio" in first
    assert "topKeywords" in first

