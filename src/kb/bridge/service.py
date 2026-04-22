"""src/kb/bridge/service.py
----------------------------------------
模块用途：Bridge 服务层，连接 Obsidian 插件与本地任务系统。
主要职责：
    1. 处理导入请求、任务投递、状态查询与重启控制。
    2. 对外提供稳定的文件/命令接口给前端插件。
输入输出：输入：插件侧请求与任务参数。输出：状态响应、任务文件与日志。
边界约束：保证并发安全，避免任务文件竞争写入。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

import base64
import json
import queue
import re
import threading
from dataclasses import asdict, dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from kb.operations.query import runQuery
from kb.orchestrator import IngestOrchestrator
from kb.orchestrator.taskRunner import buildRunner
from kb.paths import KBPaths
from kb.tasks import loadTask
from kb.utils.files import atomicWrite
from kb.utils.timestamps import utcNowIso


ALLOWED_IMPORT_CATEGORIES = {"articles", "papers", "notes"}
ALLOWED_IMPORT_SUFFIXES = {
    ".md",
    ".txt",
    ".pdf",
    ".docx",
    ".pptx",
    ".xlsx",
    ".xls",
    ".eml",
    ".html",
    ".htm",
    ".wav",
    ".mp3",
    ".m4a",
    ".mp4",
    ".flac",
    ".aiff",
    ".url",
}
ALLOWED_CHAT_APPLY_ACTIONS = {"saveAnalysis", "saveComparison"}


@dataclass
class BridgeEvent:
    eventId: str
    role: str
    kind: str
    text: str
    createdAt: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class BridgeJob:
    jobId: str
    jobType: str
    fileName: str
    category: str
    rawPath: str
    createdAt: str
    status: str = "queued"
    taskId: str | None = None
    sourceSlug: str | None = None
    domain: str | None = None
    sourcePage: str | None = None
    reportPath: str | None = None
    errorMessage: str | None = None
    updatedAt: str | None = None


@dataclass
class ChatSession:
    sessionId: str
    createdAt: str
    updatedAt: str
    title: str = "新对话"
    lastQuestion: str | None = None
    lastAnswer: str | None = None
    lastContextPages: list[str] = field(default_factory=list)
    lastSavedPage: str | None = None
    workflowMode: str = "read-only"


class KbBridgeService:
    def __init__(self, repoRoot: Path, runnerName: str = "local", command: list[str] | None = None) -> None:
        self.repoRoot = repoRoot
        self.paths = KBPaths(repoRoot)
        self.paths.ensure()
        self.runnerName = runnerName
        self.command = command
        self.orchestrator = IngestOrchestrator(repoRoot, buildRunner(runnerName, command=command))
        self._jobs: dict[str, BridgeJob] = {}
        self._jobEvents: dict[str, list[BridgeEvent]] = {}
        self._chatSessions: dict[str, ChatSession] = {}
        self._chatEvents: dict[str, list[BridgeEvent]] = {}
        self._lock = threading.Lock()
        self._statePath = self.paths.outputBridge / "state.json"
        self._loadState()
        self._recoverStaleJobs()
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._worker = threading.Thread(target=self._workerLoop, name="kb-bridge-worker", daemon=True)
        self._worker.start()

    def shutdown(self) -> None:
        self._queue.put(None)
        self._worker.join(timeout=2.0)

    def health(self) -> dict[str, Any]:
        return {
            "ok": True,
            "repoRoot": str(self.repoRoot),
            "runner": self.runnerName,
            "workerAlive": self._worker.is_alive(),
            "queueSize": self._queue.qsize(),
            "recentSessionCount": len(self._chatSessions),
            "statePath": str(self._statePath),
        }

    def importRawFile(self, fileName: str, contentBase64: str, category: str) -> dict[str, Any]:
        if category not in ALLOWED_IMPORT_CATEGORIES:
            raise ValueError(f"Unsupported category: {category}")
        suffix = Path(fileName).suffix.lower()
        if suffix not in ALLOWED_IMPORT_SUFFIXES:
            raise ValueError(f"Unsupported file type: {suffix or '(none)'}")

        decoded = base64.b64decode(contentBase64.encode("utf-8"))
        targetPath = self._allocateRawPath(fileName, category)
        targetPath.write_bytes(decoded)

        now = utcNowIso()
        jobId = f"job__{targetPath.stem}__{now.replace(':', '-')}"
        job = BridgeJob(
            jobId=jobId,
            jobType="ingest",
            fileName=targetPath.name,
            category=category,
            rawPath=targetPath.relative_to(self.repoRoot).as_posix(),
            createdAt=now,
            updatedAt=now,
        )
        with self._lock:
            self._jobs[jobId] = job
            self._jobEvents[jobId] = []
            self._saveStateLocked()
        self._appendJobEvent(jobId, role="user", kind="request", text=f"导入 `{targetPath.name}` 到 `raw/{category}`。")
        self._appendJobEvent(jobId, role="system", kind="raw_saved", text=f"已写入 `{job.rawPath}`。", data={"rawPath": job.rawPath})
        self._queue.put(jobId)
        return self.getJob(jobId)

    def runRestructure(self) -> dict[str, Any]:
        with self._lock:
            for existing in sorted(self._jobs.values(), key=lambda item: item.createdAt, reverse=True):
                if existing.jobType == "restructure" and existing.status in {"queued", "running"}:
                    return asdict(existing)
        now = utcNowIso()
        jobId = f"job__restructure__{now.replace(':', '-')}"
        job = BridgeJob(
            jobId=jobId,
            jobType="restructure",
            fileName="restructure",
            category="system",
            rawPath="wiki/",
            createdAt=now,
            updatedAt=now,
        )
        with self._lock:
            self._jobs[jobId] = job
            self._jobEvents[jobId] = []
            self._saveStateLocked()
        self._appendJobEvent(jobId, role="user", kind="request", text="触发知识结构整理任务。")
        self._queue.put(jobId)
        return self.getJob(jobId)

    def getCurrentRestructureJob(self) -> dict[str, Any] | None:
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda item: item.createdAt, reverse=True)
            for job in jobs:
                if job.jobType == "restructure":
                    return asdict(job)
        return None

    def getJob(self, jobId: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(jobId)
            if job is None:
                raise KeyError(jobId)
            return asdict(job)

    def getJobEvents(self, jobId: str) -> list[dict[str, Any]]:
        with self._lock:
            events = self._jobEvents.get(jobId)
            if events is None:
                raise KeyError(jobId)
            return [asdict(item) for item in events]

    def recentJobs(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda item: item.createdAt, reverse=True)
            return [asdict(item) for item in jobs[:limit]]

    def listRecentTasks(self, limit: int = 10) -> list[dict[str, Any]]:
        tasks = self._loadTerminalTasks()
        tasks = [task for task in tasks if task.taskType == "ingest"]
        tasks.sort(key=lambda task: (task.finishedAt or task.startedAt or task.createdAt, task.createdAt), reverse=True)
        latestBySource: dict[str, Any] = {}
        ordered: list[Any] = []
        for task in tasks:
            if task.sourceSlug in latestBySource:
                continue
            latestBySource[task.sourceSlug] = task
            ordered.append(task)
        payload: list[dict[str, Any]] = []
        for task in ordered[:limit]:
            payload.append(
                {
                    "taskId": task.taskId,
                    "status": task.status,
                    "sourceSlug": task.sourceSlug,
                    "domain": task.domain,
                    "rawPath": task.rawPath,
                    "reportPath": task.reportPath,
                    "errorMessage": task.errorMessage,
                    "sourcePage": f"{task.domain}/sources/{task.sourceSlug}.md",
                }
            )
        return payload

    def pruneRecentTasks(self, keep: int = 10) -> None:
        tasksWithPaths: list[tuple[str, Path]] = []
        for folder in (self.paths.taskCompleted, self.paths.taskFailed):
            for path in folder.glob("*.md"):
                sortKey = path.stat().st_mtime_ns
                try:
                    task = loadTask(path)
                    sortKey = task.finishedAt or task.startedAt or task.createdAt or str(sortKey)
                except Exception:
                    sortKey = f"fallback::{sortKey}"
                tasksWithPaths.append((str(sortKey), path))
        tasksWithPaths.sort(key=lambda item: item[0], reverse=True)
        for _, path in tasksWithPaths[keep:]:
            try:
                path.unlink()
            except FileNotFoundError:
                continue

    def createChatSession(self) -> dict[str, Any]:
        now = utcNowIso()
        sessionId = f"chat__{now.replace(':', '-')}"
        session = ChatSession(sessionId=sessionId, createdAt=now, updatedAt=now)
        with self._lock:
            self._chatSessions[sessionId] = session
            self._chatEvents[sessionId] = []
        self._appendChatEvent(sessionId, role="system", kind="session_created", text="已创建基于当前 wiki 的对话会话。")
        return self.getChatSession(sessionId)

    def getChatSession(self, sessionId: str) -> dict[str, Any]:
        with self._lock:
            session = self._chatSessions.get(sessionId)
            if session is None:
                raise KeyError(sessionId)
            return asdict(session)

    def listChatSessions(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._lock:
            sessions = sorted(self._chatSessions.values(), key=lambda item: item.updatedAt, reverse=True)
            return [asdict(item) for item in sessions[:limit]]

    def getChatEvents(self, sessionId: str) -> list[dict[str, Any]]:
        with self._lock:
            events = self._chatEvents.get(sessionId)
            if events is None:
                raise KeyError(sessionId)
            return [asdict(item) for item in events]

    def chatMessage(self, sessionId: str, message: str) -> dict[str, Any]:
        question = message.strip()
        if not question:
            raise ValueError("Message is required.")
        self.getChatSession(sessionId)
        self._appendChatEvent(sessionId, role="user", kind="message", text=question)
        self._appendChatEvent(sessionId, role="system", kind="thinking", text="正在读取 wiki 并组织回答。")
        result = runQuery(self.repoRoot, question, topK=5, save=None)
        with self._lock:
            session = self._chatSessions[sessionId]
            session.updatedAt = utcNowIso()
            session.title = session.title if session.title != "新对话" else question[:40]
            session.lastQuestion = question
            session.lastAnswer = result.answerMarkdown
            session.lastContextPages = result.contextPages
        self._appendChatEvent(sessionId, role="assistant", kind="answer", text=result.answerMarkdown, data={"contextPages": result.contextPages})
        return {"session": self.getChatSession(sessionId), "events": self.getChatEvents(sessionId)}

    def applyChatAction(self, sessionId: str, action: str) -> dict[str, Any]:
        if action not in ALLOWED_CHAT_APPLY_ACTIONS:
            raise ValueError(f"Unsupported action: {action}")
        with self._lock:
            session = self._chatSessions.get(sessionId)
            if session is None:
                raise KeyError(sessionId)
            if not session.lastQuestion:
                raise ValueError("This session has no answer to apply.")
            question = session.lastQuestion
        saveTarget = "analysis" if action == "saveAnalysis" else "comparison"
        result = runQuery(self.repoRoot, question, topK=5, save=saveTarget)
        with self._lock:
            session = self._chatSessions[sessionId]
            session.updatedAt = utcNowIso()
            session.lastSavedPage = result.savedPage
        self._appendChatEvent(sessionId, role="system", kind="apply_completed", text=f"已更新 `wiki/{result.savedPage}.md`。", data={"savedPage": result.savedPage})
        return {"session": self.getChatSession(sessionId), "savedPage": result.savedPage, "events": self.getChatEvents(sessionId)}

    def _workerLoop(self) -> None:
        while True:
            jobId = self._queue.get()
            if jobId is None:
                return
            self._runJob(jobId)

    def _runJob(self, jobId: str) -> None:
        job = self.getJob(jobId)
        self._updateJob(jobId, status="running")
        self._appendJobEvent(jobId, role="system", kind="task_running", text="任务已进入执行阶段。")
        try:
            if job["jobType"] == "restructure":
                self._appendJobEvent(jobId, role="system", kind="task_create", text="正在创建知识结构整理任务。")
                task = self.orchestrator.createRestructureTask()
                self._updateJob(jobId, taskId=task.taskId)
                self._appendJobEvent(
                    jobId,
                    role="system",
                    kind="task_created",
                    text=f"已创建任务 `{task.taskId}`。",
                    data={"taskId": task.taskId, "taskType": task.taskType},
                )
                self._appendJobEvent(jobId, role="codex", kind="codex_start", text="正在调用 Codex 执行知识结构整理。")
                task = self.orchestrator.runTask(task)
                restructureMessage = None if task.status == "completed" else "整理失败，详情见 wiki/log.md。"
                self._updateJob(jobId, status=task.status, reportPath=task.reportPath, errorMessage=restructureMessage)
                self._appendJobEvent(
                    jobId,
                    role="system",
                    kind="completed" if task.status == "completed" else "failed",
                    text="知识结构整理已完成。" if task.status == "completed" else (task.errorMessage or "知识结构整理失败。"),
                    data={"reportPath": task.reportPath},
                )
                self.pruneRecentTasks(keep=10)
                return

            rawPath = self.repoRoot / job["rawPath"]
            self._appendJobEvent(jobId, role="system", kind="task_create", text="正在创建 ingest 任务文件。")
            task = self.orchestrator.createIngestTask(rawPath)
            self._updateJob(jobId, taskId=task.taskId, sourceSlug=task.sourceSlug, domain=task.domain)
            self._appendJobEvent(
                jobId,
                role="system",
                kind="task_created",
                text=f"已创建任务 `{task.taskId}`。",
                data={"taskId": task.taskId, "sourceSlug": task.sourceSlug, "domain": task.domain},
            )
            self._appendJobEvent(jobId, role="codex", kind="codex_start", text="正在调用 Codex 处理 raw source。")
            task = self.orchestrator.runIngestTask(task)
            sourcePage = f"{task.domain}/sources/{task.sourceSlug}.md"
            self._updateJob(
                jobId,
                status=task.status,
                reportPath=task.reportPath,
                errorMessage=task.errorMessage,
                sourcePage=sourcePage,
                sourceSlug=task.sourceSlug,
                domain=task.domain,
            )
            self._appendJobEvent(
                jobId,
                role="system",
                kind="completed" if task.status == "completed" else "failed",
                text=f"任务完成，已更新 `{sourcePage}`。" if task.status == "completed" else (task.errorMessage or "任务失败。"),
                data={"sourcePage": sourcePage, "reportPath": task.reportPath},
            )
            self.pruneRecentTasks(keep=10)
        except Exception as exc:
            self._appendJobEvent(jobId, role="system", kind="failed", text=str(exc))
            if job.get("jobType") == "restructure":
                self._updateJob(jobId, status="failed", errorMessage="整理失败，详情见 wiki/log.md。")
            else:
                self._updateJob(jobId, status="failed", errorMessage=str(exc))

    def _updateJob(self, jobId: str, **changes: Any) -> None:
        with self._lock:
            job = self._jobs[jobId]
            for key, value in changes.items():
                setattr(job, key, value)
            job.updatedAt = utcNowIso()
            self._saveStateLocked()

    def _appendJobEvent(self, jobId: str, *, role: str, kind: str, text: str, data: dict[str, Any] | None = None) -> None:
        event = BridgeEvent(
            eventId=f"{jobId}__{len(self._jobEvents.get(jobId, [])) + 1}",
            role=role,
            kind=kind,
            text=text,
            createdAt=utcNowIso(),
            data=data or {},
        )
        with self._lock:
            self._jobEvents.setdefault(jobId, []).append(event)
            self._saveStateLocked()

    def _appendChatEvent(self, sessionId: str, *, role: str, kind: str, text: str, data: dict[str, Any] | None = None) -> None:
        event = BridgeEvent(
            eventId=f"{sessionId}__{len(self._chatEvents.get(sessionId, [])) + 1}",
            role=role,
            kind=kind,
            text=text,
            createdAt=utcNowIso(),
            data=data or {},
        )
        with self._lock:
            self._chatEvents.setdefault(sessionId, []).append(event)
            if sessionId in self._chatSessions:
                self._chatSessions[sessionId].updatedAt = event.createdAt
            self._saveStateLocked()

    def _loadTerminalTasks(self) -> list[Any]:
        taskPaths: list[Path] = []
        for folder in (self.paths.taskCompleted, self.paths.taskFailed):
            taskPaths.extend(folder.glob("*.md"))
        return [loadTask(path) for path in taskPaths]

    def _allocateRawPath(self, fileName: str, category: str) -> Path:
        safeName = self._sanitizeFileName(fileName)
        folder = {"articles": self.paths.rawArticles, "papers": self.paths.rawPapers, "notes": self.paths.rawNotes}[category]
        candidate = folder / safeName
        if not candidate.exists():
            return candidate
        stem = candidate.stem
        suffix = candidate.suffix
        index = 2
        while True:
            nextPath = folder / f"{stem}-{index}{suffix}"
            if not nextPath.exists():
                return nextPath
            index += 1

    def _sanitizeFileName(self, fileName: str) -> str:
        name = Path(fileName).name.strip()
        if not name:
            raise ValueError("File name is required.")
        safe = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")
        if "." not in safe:
            raise ValueError("File name must include a supported extension.")
        return safe

    def _loadState(self) -> None:
        if not self._statePath.exists():
            return
        try:
            payload = json.loads(self._statePath.read_text(encoding="utf-8"))
        except Exception:
            return

        self._jobs = {}
        for item in payload.get("jobs", []):
            self._jobs[item["jobId"]] = BridgeJob(
                jobId=item["jobId"],
                jobType=item.get("jobType", "ingest"),
                fileName=item.get("fileName", ""),
                category=item.get("category", "articles"),
                rawPath=item.get("rawPath", ""),
                createdAt=item.get("createdAt", utcNowIso()),
                status=item.get("status", "queued"),
                taskId=item.get("taskId"),
                sourceSlug=item.get("sourceSlug"),
                domain=item.get("domain"),
                sourcePage=item.get("sourcePage"),
                reportPath=item.get("reportPath"),
                errorMessage=item.get("errorMessage"),
                updatedAt=item.get("updatedAt"),
            )

        self._jobEvents = {
            key: [BridgeEvent(**event) for event in events]
            for key, events in payload.get("jobEvents", {}).items()
        }
        self._chatSessions = {
            item["sessionId"]: ChatSession(**item)
            for item in payload.get("chatSessions", [])
        }
        self._chatEvents = {
            key: [BridgeEvent(**event) for event in events]
            for key, events in payload.get("chatEvents", {}).items()
        }

    def _recoverStaleJobs(self) -> None:
        changed = False
        with self._lock:
            for job in self._jobs.values():
                if job.status not in {"queued", "running"}:
                    continue
                if job.jobType == "restructure":
                    taskMissing = not self._taskExists(job.taskId)
                    if taskMissing:
                        job.status = "failed"
                        job.errorMessage = "Bridge restarted and previous restructure task record was missing."
                        job.updatedAt = utcNowIso()
                        self._jobEvents.setdefault(job.jobId, []).append(
                            BridgeEvent(
                                eventId=f"{job.jobId}__{len(self._jobEvents.get(job.jobId, [])) + 1}",
                                role="system",
                                kind="failed",
                                text=job.errorMessage,
                                createdAt=job.updatedAt,
                                data={},
                            )
                        )
                        changed = True
                elif job.jobType == "ingest":
                    taskMissing = not self._taskExists(job.taskId)
                    if taskMissing:
                        job.status = "failed"
                        job.errorMessage = "Bridge restarted and previous ingest task record was missing."
                        job.updatedAt = utcNowIso()
                        self._jobEvents.setdefault(job.jobId, []).append(
                            BridgeEvent(
                                eventId=f"{job.jobId}__{len(self._jobEvents.get(job.jobId, [])) + 1}",
                                role="system",
                                kind="failed",
                                text=job.errorMessage,
                                createdAt=job.updatedAt,
                                data={},
                            )
                        )
                        changed = True
            if changed:
                self._saveStateLocked()

    def _taskExists(self, taskId: str | None) -> bool:
        if not taskId:
            return False
        for folder in (self.paths.taskPending, self.paths.taskRunning, self.paths.taskCompleted, self.paths.taskFailed):
            if (folder / f"{taskId}.md").exists():
                return True
        return False

    def _saveStateLocked(self) -> None:
        payload = {
            "jobs": [asdict(item) for item in self._jobs.values()],
            "jobEvents": {key: [asdict(event) for event in events] for key, events in self._jobEvents.items()},
            "chatSessions": [asdict(item) for item in self._chatSessions.values()],
            "chatEvents": {key: [asdict(event) for event in events] for key, events in self._chatEvents.items()},
        }
        atomicWrite(self._statePath, json.dumps(payload, ensure_ascii=False, indent=2))


class KbBridgeHttpServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], repoRoot: Path, runnerName: str, command: list[str] | None = None) -> None:
        self.bridgeService = KbBridgeService(repoRoot, runnerName=runnerName, command=command)
        super().__init__(address, _BridgeRequestHandler)

    def server_close(self) -> None:
        self.bridgeService.shutdown()
        super().server_close()


class _BridgeRequestHandler(BaseHTTPRequestHandler):
    server: KbBridgeHttpServer

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            return self._writeJson(200, self.server.bridgeService.health())
        if parsed.path == "/jobs/recent":
            return self._writeJson(200, {"jobs": self.server.bridgeService.recentJobs(_readLimit(parsed.query))})
        if parsed.path == "/tasks/recent":
            return self._writeJson(200, {"tasks": self.server.bridgeService.listRecentTasks(_readLimit(parsed.query))})
        if parsed.path == "/restructure/current":
            return self._writeJson(200, {"job": self.server.bridgeService.getCurrentRestructureJob()})
        if parsed.path == "/chat/sessions":
            return self._writeJson(200, {"sessions": self.server.bridgeService.listChatSessions(_readLimit(parsed.query))})
        if parsed.path.startswith("/jobs/") and parsed.path.endswith("/events"):
            jobId = parsed.path.removeprefix("/jobs/").removesuffix("/events").strip("/")
            try:
                return self._writeJson(200, {"events": self.server.bridgeService.getJobEvents(jobId)})
            except KeyError:
                return self._writeJson(404, {"error": "Job not found."})
        if parsed.path.startswith("/jobs/"):
            jobId = parsed.path.split("/", maxsplit=2)[2]
            try:
                return self._writeJson(200, self.server.bridgeService.getJob(jobId))
            except KeyError:
                return self._writeJson(404, {"error": "Job not found."})
        if parsed.path.startswith("/chat/") and parsed.path.endswith("/events"):
            sessionId = parsed.path.removeprefix("/chat/").removesuffix("/events").strip("/")
            try:
                return self._writeJson(200, {"events": self.server.bridgeService.getChatEvents(sessionId)})
            except KeyError:
                return self._writeJson(404, {"error": "Chat session not found."})
        if parsed.path.startswith("/chat/"):
            sessionId = parsed.path.split("/", maxsplit=2)[2]
            try:
                return self._writeJson(200, self.server.bridgeService.getChatSession(sessionId))
            except KeyError:
                return self._writeJson(404, {"error": "Chat session not found."})
        return self._writeJson(404, {"error": "Not found."})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            payload = self._readJson()
            if parsed.path == "/ingest/import":
                job = self.server.bridgeService.importRawFile(
                    fileName=payload["fileName"],
                    contentBase64=payload["contentBase64"],
                    category=payload["category"],
                )
                return self._writeJson(202, job)
            if parsed.path == "/restructure/run":
                job = self.server.bridgeService.runRestructure()
                return self._writeJson(202, job)
            if parsed.path == "/chat/sessions":
                return self._writeJson(201, self.server.bridgeService.createChatSession())
            if parsed.path.startswith("/chat/") and parsed.path.endswith("/message"):
                sessionId = parsed.path.removeprefix("/chat/").removesuffix("/message").strip("/")
                return self._writeJson(200, self.server.bridgeService.chatMessage(sessionId, payload["message"]))
            if parsed.path.startswith("/chat/") and parsed.path.endswith("/apply"):
                sessionId = parsed.path.removeprefix("/chat/").removesuffix("/apply").strip("/")
                return self._writeJson(200, self.server.bridgeService.applyChatAction(sessionId, payload["action"]))
        except KeyError as exc:
            return self._writeJson(400, {"error": f"Missing field: {exc}"})
        except ValueError as exc:
            return self._writeJson(400, {"error": str(exc)})
        return self._writeJson(404, {"error": "Not found."})

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _readJson(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        data = self.rfile.read(length) if length else b"{}"
        return json.loads(data.decode("utf-8"))

    def _writeJson(self, statusCode: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(statusCode)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _readLimit(query: str) -> int:
    parsed = parse_qs(query)
    try:
        return max(1, int(parsed.get("limit", ["10"])[0]))
    except ValueError:
        return 10
