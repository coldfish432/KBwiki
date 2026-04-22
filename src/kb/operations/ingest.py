"""src/kb/operations/ingest.py
----------------------------------------
模块用途：业务操作层，对外暴露 ingest/query/lint/restructure 入口。
主要职责：
    1. 封装跨模块调用顺序，减少脚本层耦合。
    2. 返回结构化结果供 CLI、Bridge 与测试复用。
输入输出：输入：运行参数、仓库路径、任务上下文。输出：操作结果对象与产物路径。
边界约束：保持接口稳定；变更时同步更新调用脚本与测试。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

import posixpath
import re
from pathlib import Path

from kb.config import loadSettings
from kb.models import ExtractedKnowledge, IngestResult, PageRecord, SourceDocument
from kb.parsers import parseWithMarkItDown
from kb.paths import KBPaths
from kb.restructure import computeAndCacheClusterStats
from kb.utils.slug import pageNameSlug, slugify
from kb.utils.timestamps import utcNowIso
from kb.wiki.metaStore import addParagraphAnchors, writeMetaDocument
from kb.wiki import appendLogEvent, rebuildIndex, upsertPage


def parseSource(path: Path) -> SourceDocument:
    return parseWithMarkItDown(path)


def extractKnowledge(document: SourceDocument) -> ExtractedKnowledge:
    body = document.body.strip()
    lines = [line.strip("-* ").strip() for line in body.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    paragraphs = [line for line in lines if len(line.split()) >= 4]
    summary = " ".join(paragraphs[:2])[:500] if paragraphs else body[:500]
    keyClaims: list[str] = []
    for line in paragraphs[:6]:
        if line not in keyClaims:
            keyClaims.append(line[:220])
        if len(keyClaims) == 5:
            break

    candidates = re.findall(r"\b[A-Z][a-zA-Z0-9\-]{2,}(?:\s+[A-Z][a-zA-Z0-9\-]{2,})*\b", body)
    entities = [item for item in _unique(candidates) if item.lower() not in {"the", "this", "that", "summary", "source"}][:8]
    concepts = [
        item
        for item in _unique(re.findall(r"\b[a-z][a-z0-9\-]{4,}\b", body.lower()))
        if item
        not in {
            "about",
            "therefore",
            "however",
            "query",
            "while",
            "keeps",
            "argues",
            "instead",
            "every",
            "there",
            "where",
            "from",
        }
    ][:8]
    topics = [document.title]
    openQuestions = ["后续来源还应验证或补强什么？"]
    sourceNotes = [f"[source: {slugify(document.sourcePath.stem)}]"]
    return ExtractedKnowledge(
        summary=summary or document.title,
        keyClaims=keyClaims or [document.title],
        entities=entities,
        concepts=concepts[:6],
        topics=_unique(topics),
        openQuestions=openQuestions,
        sourceNotes=sourceNotes,
    )


def classifyIngestDomain(repoRoot: Path, sourcePath: Path) -> tuple[str, str]:
    paths = KBPaths(repoRoot)
    document = parseSource(sourcePath)
    extracted = extractKnowledge(document)
    return _classifyDomain(paths, document, extracted)


def _classifyDomain(paths: KBPaths, document: SourceDocument, extracted: ExtractedKnowledge) -> tuple[str, str]:
    candidateDomains = [domain for domain in paths.listDomains() if domain != "general"]
    if not candidateDomains:
        return "general", "low"

    sourceTokens = _tokenize(" ".join([document.title, document.body, *extracted.entities, *extracted.concepts, *extracted.topics, document.sourcePath.stem]))
    if not sourceTokens:
        return "general", "low"

    scored: list[tuple[int, str]] = []
    for domain in candidateDomains:
        vocab = _domainVocabulary(paths, domain)
        if not vocab:
            continue
        score = len(sourceTokens & vocab)
        if domain.casefold() in sourceTokens:
            score += 2
        scored.append((score, domain))

    if not scored:
        return "general", "low"

    scored.sort(reverse=True)
    bestScore, bestDomain = scored[0]
    secondScore = scored[1][0] if len(scored) > 1 else 0
    if bestScore >= 2 and bestScore >= secondScore + 1:
        return bestDomain, "high"
    return "general", "low"


def _domainVocabulary(paths: KBPaths, domain: str) -> set[str]:
    vocabulary = _tokenize(domain)
    for pageType in ("source", "topic", "concept", "entity", "analysis", "comparison"):
        folder = paths.pageDir(domain, pageType)
        if not folder.exists():
            continue
        for path in folder.glob("*.md"):
            vocabulary |= _tokenize(path.stem)
            text = path.read_text(encoding="utf-8")
            head = text.splitlines()[0] if text else ""
            vocabulary |= _tokenize(head)
    return vocabulary


def _tokenize(text: str) -> set[str]:
    normalized = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    parts = re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", normalized)
    return {part.casefold() for part in parts if len(part) >= 2}


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _pageRef(domain: str, pageType: str, slug: str) -> str:
    folder = {
        "source": "sources",
        "topic": "topics",
        "concept": "concepts",
        "entity": "entities",
        "comparison": "comparisons",
        "analysis": "analyses",
    }[pageType]
    return f"{domain}/{folder}/{slug}"


def _metaRef(domain: str, sourceSlug: str) -> str:
    return f"_meta/{domain}/sources/{sourceSlug}.md"


def _relativeMdLink(fromPageRef: str, targetPath: str, anchor: str | None = None) -> str:
    fromDir = posixpath.dirname(f"{fromPageRef}.md")
    relative = posixpath.relpath(targetPath, start=fromDir)
    if anchor:
        return f"{relative}#{anchor}"
    return relative


def _bulletLinks(domain: str, pageType: str, names: list[str]) -> list[str]:
    slugFunc = slugify if pageType == "source" else pageNameSlug
    items = [f"- [[{_pageRef(domain, pageType, slugFunc(name))}]]" for name in names]
    return items or ["- (none)"]


def _pageTitle(pageType: str, title: str) -> str:
    heading = {
        "source": "来源",
        "topic": "主题",
        "concept": "概念",
        "entity": "实体",
        "analysis": "分析",
        "comparison": "对比",
    }.get(pageType, pageType)
    return f"{heading}：{title}"


def _sourcePage(
    document: SourceDocument,
    extracted: ExtractedKnowledge,
    domain: str,
    *,
    metaSourcePath: str,
    paragraphAnchors: list[str],
) -> PageRecord:
    slug = slugify(document.sourcePath.stem)
    now = utcNowIso()
    entities = extracted.entities[:5]
    concepts = extracted.concepts[:5]
    topics = extracted.topics[:3]
    sourceRef = _pageRef(domain, "source", slug)
    metaPageLink = _relativeMdLink(sourceRef, metaSourcePath)
    evidenceItems = []
    for claim, anchor in zip(extracted.keyClaims, paragraphAnchors):
        evidenceLink = _relativeMdLink(sourceRef, metaSourcePath, anchor)
        evidenceItems.append(f"- [{claim}]({evidenceLink})")

    body = "\n".join(
        [
            f"# 来源：{document.title}",
            "",
            "## 摘要",
            extracted.summary,
            "",
            "## 关键观点",
            *[f"- {claim}" for claim in extracted.keyClaims],
            "",
            "## 提及的实体",
            *_bulletLinks(domain, "entity", entities),
            "",
            "## 提及的概念",
            *_bulletLinks(domain, "concept", concepts),
            "",
            "## 相关主题",
            *_bulletLinks(domain, "topic", topics),
            "",
            "## 开放问题",
            *[f"- {question}" for question in extracted.openQuestions],
            "",
            "## 来源说明",
            *[f"- {note}" for note in extracted.sourceNotes],
            "",
            "## 元文档",
            f"- [查看转换元文档]({metaPageLink})",
            "## 证据定位",
            *(evidenceItems or ["- 暂无可定位段落。"]),
        ]
    )
    return PageRecord(
        pageType="source",
        slug=slug,
        title=_pageTitle("source", document.title),
        domain=domain,
        domainConfidence="high",
        domainSource="ingest",
        summary=extracted.summary,
        sourcePath=document.sourcePath.as_posix(),
        relatedPages=[
            *[_pageRef(domain, "entity", pageNameSlug(name)) for name in entities],
            *[_pageRef(domain, "concept", pageNameSlug(name)) for name in concepts],
            *[_pageRef(domain, "topic", pageNameSlug(name)) for name in topics],
        ],
        tags=["source", domain],
        body=body,
        createdAt=now,
        updatedAt=now,
    )


def _aggregatePage(
    pageType: str,
    title: str,
    extracted: ExtractedKnowledge,
    sourceSlug: str,
    domain: str,
    *,
    metaSourcePath: str,
    primaryAnchor: str | None,
) -> PageRecord:
    slug = pageNameSlug(title)
    now = utcNowIso()
    heading = {
        "topic": "主题",
        "concept": "概念",
        "entity": "实体",
        "analysis": "分析",
        "comparison": "对比",
        "source": "来源",
    }.get(pageType, pageType)
    sourceRef = _pageRef(domain, "source", sourceSlug)
    pageRef = _pageRef(domain, pageType, slug)
    metaEvidenceLink = _relativeMdLink(pageRef, metaSourcePath, primaryAnchor)
    body = "\n".join(
        [
            f"# {heading}：{title}",
            "",
            "## 摘要",
            f"{title} 已收录到知识库，并与来源页面 `[[{sourceRef}]]` 建立关联。 [source: {sourceSlug}] [证据]({metaEvidenceLink})",
            "",
            "## 说明",
            f"- 本页基于 `[[{sourceRef}]]` 新建或更新。",
            f"- 当前摘要：{extracted.summary[:180]}",
            "",
            "## 相关页面",
            f"- [[{sourceRef}]]",
        ]
    )
    return PageRecord(
        pageType=pageType,
        slug=slug,
        title=_pageTitle(pageType, title),
        domain=domain,
        domainConfidence="high",
        domainSource="ingest",
        summary=extracted.summary[:180],
        sourceCount=1,
        relatedPages=[sourceRef],
        tags=[pageType, domain],
        body=body,
        createdAt=now,
        updatedAt=now,
    )


def _analysisPage(
    document: SourceDocument,
    extracted: ExtractedKnowledge,
    domain: str,
    *,
    metaSourcePath: str,
    primaryAnchor: str | None,
) -> PageRecord:
    sourceSlug = slugify(document.sourcePath.stem)
    slug = pageNameSlug(f"分析导入{document.title}")
    now = utcNowIso()
    sourceRef = _pageRef(domain, "source", sourceSlug)
    pageRef = _pageRef(domain, "analysis", slug)
    metaEvidenceLink = _relativeMdLink(pageRef, metaSourcePath, primaryAnchor)
    body = "\n".join(
        [
            f"# 分析：导入 {document.title}",
            "",
            "## 摘要",
            extracted.summary,
            "",
            "## 观察",
            *[f"- {claim} [source: {sourceSlug}] [证据]({metaEvidenceLink})" for claim in extracted.keyClaims],
            "",
            "## 相关页面",
            f"- [[{sourceRef}]]",
        ]
    )
    return PageRecord(
        pageType="analysis",
        slug=slug,
        title=_pageTitle("analysis", f"导入 {document.title}"),
        domain=domain,
        domainConfidence="high",
        domainSource="ingest",
        summary=extracted.summary[:180],
        relatedPages=[sourceRef],
        tags=["analysis", "ingest", domain],
        body=body,
        createdAt=now,
        updatedAt=now,
    )


def ingestSource(
    repoRoot: Path,
    sourcePath: Path,
    *,
    dryRun: bool = False,
    noLlm: bool = False,
    persistAnalysisPage: bool = False,
    domain: str | None = None,
) -> IngestResult:
    _ = loadSettings(repoRoot)
    paths = KBPaths(repoRoot)
    paths.ensure()
    document = parseSource(sourcePath)
    extracted = extractKnowledge(document)
    matchedDomain, _ = _classifyDomain(paths, document, extracted)
    selectedDomain = domain or matchedDomain
    sourceSlug = slugify(sourcePath.stem)
    result = IngestResult(sourceSlug=sourceSlug)
    if dryRun:
        _, paragraphAnchors = addParagraphAnchors(document.body)
    else:
        _, paragraphAnchors = writeMetaDocument(paths, document, selectedDomain, sourceSlug)
    metaRef = _metaRef(selectedDomain, sourceSlug)
    primaryAnchor = paragraphAnchors[0] if paragraphAnchors else None

    pages = [
        _sourcePage(
            document,
            extracted,
            selectedDomain,
            metaSourcePath=metaRef,
            paragraphAnchors=paragraphAnchors,
        )
    ]
    pages.extend(
        _aggregatePage(
            "topic",
            title,
            extracted,
            sourceSlug,
            selectedDomain,
            metaSourcePath=metaRef,
            primaryAnchor=primaryAnchor,
        )
        for title in extracted.topics[:3]
    )
    pages.extend(
        _aggregatePage(
            "concept",
            title,
            extracted,
            sourceSlug,
            selectedDomain,
            metaSourcePath=metaRef,
            primaryAnchor=primaryAnchor,
        )
        for title in extracted.concepts[:5]
    )
    pages.extend(
        _aggregatePage(
            "entity",
            title,
            extracted,
            sourceSlug,
            selectedDomain,
            metaSourcePath=metaRef,
            primaryAnchor=primaryAnchor,
        )
        for title in extracted.entities[:5]
    )
    if persistAnalysisPage:
        pages.append(
            _analysisPage(
                document,
                extracted,
                selectedDomain,
                metaSourcePath=metaRef,
                primaryAnchor=primaryAnchor,
            )
        )

    for page in pages:
        rel = _pageRef(page.domain, page.pageType, page.slug)
        if dryRun:
            result.touchedPages.append(rel)
            continue
        _, created = upsertPage(paths, page)
        result.touchedPages.append(rel)
        if created:
            result.createdPages.append(rel)
        else:
            result.updatedPages.append(rel)

    if not dryRun:
        rebuildIndex(paths)
        appendLogEvent(paths, "ingest", f"{sourceSlug} ({selectedDomain})", result.createdPages, result.updatedPages)
        computeAndCacheClusterStats(repoRoot)
    return result
