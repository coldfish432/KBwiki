"""src/kb/models.py
----------------------------------------
模块用途：全局数据模型定义，集中声明跨模块共享的数据结构。
主要职责：
    1. 定义 Source/Task/Page/Query 等核心模型。
    2. 通过类型约束提升边界校验与可维护性。
输入输出：输入：业务层传入字段。输出：类型安全的数据对象。
边界约束：字段变更需评估序列化兼容性并同步测试。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field


class SourceDocument(BaseModel):
    title: str
    sourcePath: Path
    body: str
    contentType: str


class ExtractedKnowledge(BaseModel):
    summary: str
    keyClaims: list[str] = Field(default_factory=list)
    entities: list[str] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    openQuestions: list[str] = Field(default_factory=list)
    sourceNotes: list[str] = Field(default_factory=list)


class PageRecord(BaseModel):
    pageType: str
    slug: str
    title: str
    domain: str = "general"
    domainConfidence: str = "high"
    domainSource: str = "ingest"
    summary: str = ""
    sourcePath: str | None = None
    sourceCount: int | None = None
    relatedPages: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    body: str = ""
    createdAt: str
    updatedAt: str


class IngestResult(BaseModel):
    sourceSlug: str
    createdPages: list[str] = Field(default_factory=list)
    updatedPages: list[str] = Field(default_factory=list)
    failedPages: list[str] = Field(default_factory=list)
    touchedPages: list[str] = Field(default_factory=list)


class QueryResult(BaseModel):
    question: str
    answerMarkdown: str
    contextPages: list[str] = Field(default_factory=list)
    savedPage: str | None = None


class LintFinding(BaseModel):
    category: str
    page: str | None = None
    detail: str


class LintResult(BaseModel):
    findings: list[LintFinding] = Field(default_factory=list)
    reportPath: str


class TaskRecord(BaseModel):
    taskId: str
    taskType: str
    sourceSlug: str
    rawPath: str
    domain: str = "general"
    createdAt: str
    status: str = "pending"
    goal: str
    allowedReadPaths: list[str] = Field(default_factory=list)
    allowedWritePaths: list[str] = Field(default_factory=list)
    requiredOutputs: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    doneDefinition: list[str] = Field(default_factory=list)
    taskPath: str | None = None
    startedAt: str | None = None
    finishedAt: str | None = None
    changedFiles: list[str] = Field(default_factory=list)
    reportPath: str | None = None
    errorMessage: str | None = None


class TaskRunResult(BaseModel):
    success: bool
    changedFiles: list[str] = Field(default_factory=list)
    stdoutPath: str | None = None
    stderrPath: str | None = None
    message: str = ""
