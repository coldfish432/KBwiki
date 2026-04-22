from __future__ import annotations

import base64
import time

from kb.bridge import KbBridgeService


def test_importRawFileRunsIngestJob(repoRoot) -> None:
    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        payload = base64.b64encode(b"# Sample\n\nBridge import body.\n").decode("utf-8")
        job = service.importRawFile("sample.md", payload, "articles")

        result = _waitForJob(service, job["jobId"])
        assert result["status"] == "completed"
        assert (repoRoot / "raw" / "articles" / "sample.md").exists()
        assert (repoRoot / "wiki" / "general" / "sources" / "sample.md").exists()
    finally:
        service.shutdown()


def test_jobEventsCaptureLifecycle(repoRoot) -> None:
    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        payload = base64.b64encode(b"# Sample\n\nBridge import body.\n").decode("utf-8")
        job = service.importRawFile("sample.md", payload, "articles")
        _waitForJob(service, job["jobId"])

        events = service.getJobEvents(job["jobId"])
        kinds = [event["kind"] for event in events]
        assert "request" in kinds
        assert "task_created" in kinds
        assert "completed" in kinds
    finally:
        service.shutdown()


def test_chatMessageAndApplyAction(repoRoot) -> None:
    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        payload = base64.b64encode(b"# Sample\n\nBridge import body.\n").decode("utf-8")
        job = service.importRawFile("sample.md", payload, "articles")
        _waitForJob(service, job["jobId"])

        session = service.createChatSession()
        reply = service.chatMessage(session["sessionId"], "sample 讲了什么？")
        events = reply["events"]
        assert any(event["kind"] == "answer" for event in events)

        applied = service.applyChatAction(session["sessionId"], "saveAnalysis")
        assert applied["savedPage"] is not None
        assert (repoRoot / "wiki" / "general" / "analyses").exists()
    finally:
        service.shutdown()


def test_listRecentTasksReturnsTaskData(repoRoot) -> None:
    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        payload = base64.b64encode(b"# Sample\n\nBridge import body.\n").decode("utf-8")
        job = service.importRawFile("sample.md", payload, "articles")

        _waitForJob(service, job["jobId"])
        tasks = service.listRecentTasks(limit=5)
        assert tasks
        assert tasks[0]["sourceSlug"] == "sample"
        assert tasks[0]["sourcePage"] == "general/sources/sample.md"
    finally:
        service.shutdown()


def test_bridgeStatePersistsAcrossRestart(repoRoot) -> None:
    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        payload = base64.b64encode(b"# Sample\n\nBridge import body.\n").decode("utf-8")
        job = service.importRawFile("sample.md", payload, "articles")
        _waitForJob(service, job["jobId"])
        jobId = job["jobId"]
    finally:
        service.shutdown()

    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        restored = service.getJob(jobId)
        assert restored["jobId"] == jobId
        events = service.getJobEvents(jobId)
        assert events
    finally:
        service.shutdown()


def test_runRestructureCreatesAndCompletesJob(repoRoot) -> None:
    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        job = service.runRestructure()
        result = _waitForJob(service, job["jobId"])
        assert result["jobType"] == "restructure"
        assert result["status"] in {"completed", "failed"}
        current = service.getCurrentRestructureJob()
        assert current is not None
        assert current["jobId"] == job["jobId"]
    finally:
        service.shutdown()


def test_restructureMovesGeneralPagesIntoStableDomain(repoRoot) -> None:
    from kb.operations.restructure import restructureKnowledgeBase
    generalTopic = repoRoot / "wiki" / "general" / "topics"
    generalTopic.mkdir(parents=True, exist_ok=True)
    for index in range(4):
        path = generalTopic / f"slayModTopic{index}.md"
        path.write_text(
            (
                "---\n"
                "type: topic\n"
                f"title: 主题：Slay Mod {index}\n"
                "createdAt: 2026-04-20T00:00:00+00:00\n"
                "updatedAt: 2026-04-20T00:00:00+00:00\n"
                "tags: [topic]\n"
                "---\n\n"
                "# 主题：Slay Mod\n\n"
                "BaseMod ModTheSpire jar maven slay the spire modding\n"
            ),
            encoding="utf-8",
        )

    changed = restructureKnowledgeBase(repoRoot)
    assert any(item.startswith("wiki/gameMod/topics/") for item in changed)
    assert (repoRoot / "wiki" / "gameMod" / "topics" / "slayModTopic0.md").exists()


def test_listRecentTasksKeepsLatestPerSource(repoRoot) -> None:
    from kb.tasks import buildIngestTask, writeTask
    from kb.paths import KBPaths

    paths = KBPaths(repoRoot)
    rawPath = repoRoot / "raw" / "articles" / "dup.md"
    rawPath.write_text("# Dup\n\nBody.\n", encoding="utf-8")

    failedTask = buildIngestTask(rawPath.relative_to(repoRoot))
    failedTask.status = "failed"
    failedTask.errorMessage = "old failure"
    failedTask.createdAt = "2026-04-20T10:00:00+00:00"
    failedTask.startedAt = "2026-04-20T10:00:00+00:00"
    failedTask.finishedAt = "2026-04-20T10:00:01+00:00"
    writeTask(paths, failedTask, status="failed")

    completedTask = buildIngestTask(rawPath.relative_to(repoRoot))
    completedTask.status = "completed"
    completedTask.createdAt = "2026-04-20T10:05:00+00:00"
    completedTask.startedAt = "2026-04-20T10:05:00+00:00"
    completedTask.finishedAt = "2026-04-20T10:05:01+00:00"
    writeTask(paths, completedTask, status="completed")

    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        tasks = service.listRecentTasks(limit=10)
        dupTasks = [task for task in tasks if task["sourceSlug"] == "dup"]
        assert len(dupTasks) == 1
        assert dupTasks[0]["status"] == "completed"
    finally:
        service.shutdown()


def test_listRecentTasksIgnoresPendingAndRunningFiles(repoRoot) -> None:
    from kb.tasks import buildIngestTask, writeTask
    from kb.paths import KBPaths

    paths = KBPaths(repoRoot)
    rawPath = repoRoot / "raw" / "articles" / "live.md"
    rawPath.write_text("# Live\n\nBody.\n", encoding="utf-8")

    pendingTask = buildIngestTask(rawPath.relative_to(repoRoot))
    writeTask(paths, pendingTask, status="pending")

    runningTask = buildIngestTask(rawPath.relative_to(repoRoot))
    writeTask(paths, runningTask, status="running")

    failedTask = buildIngestTask(rawPath.relative_to(repoRoot))
    failedTask.status = "failed"
    failedTask.errorMessage = "failed"
    failedTask.finishedAt = "2026-04-20T10:05:01+00:00"
    writeTask(paths, failedTask, status="failed")

    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        tasks = service.listRecentTasks(limit=10)
        liveTasks = [task for task in tasks if task["sourceSlug"] == "live"]
        assert len(liveTasks) == 1
        assert liveTasks[0]["status"] == "failed"
    finally:
        service.shutdown()


def test_pruneRecentTasksKeepsOnlyLatestTenTerminalTasks(repoRoot) -> None:
    from kb.tasks import buildIngestTask, writeTask
    from kb.paths import KBPaths

    paths = KBPaths(repoRoot)
    for index in range(12):
        rawPath = repoRoot / "raw" / "articles" / f"keep-{index}.md"
        rawPath.write_text(f"# Keep {index}\n\nBody.\n", encoding="utf-8")
        task = buildIngestTask(rawPath.relative_to(repoRoot))
        task.status = "completed"
        task.createdAt = f"2026-04-20T10:{index:02d}:00+00:00"
        task.startedAt = task.createdAt
        task.finishedAt = f"2026-04-20T10:{index:02d}:30+00:00"
        writeTask(paths, task, status="completed")

    service = KbBridgeService(repoRoot, runnerName="mock")
    try:
        service.pruneRecentTasks(keep=10)
    finally:
        service.shutdown()

    remaining = sorted(paths.taskCompleted.glob("*.md"))
    remainingNames = [path.name for path in remaining if path.name != ".gitkeep"]
    assert len(remainingNames) == 10
    assert all("keep-0" not in name and "keep-1" not in name for name in remainingNames)


def _waitForJob(service: KbBridgeService, jobId: str) -> dict[str, object]:
    deadline = time.time() + 5.0
    while time.time() < deadline:
        job = service.getJob(jobId)
        if job["status"] in {"completed", "failed"}:
            return job
        time.sleep(0.05)
    raise AssertionError(f"Timed out waiting for bridge job: {jobId}")
