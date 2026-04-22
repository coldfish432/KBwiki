"""
src/kb/restructure/clusterScoring.py
----------------------------------------
聚类统计与置信度评分模块。

模块用途：
    1. 从现有 wiki 页面图中提取连通簇，计算结构化指标。
    2. 基于“图结构 + 风险惩罚”得到簇级 confidence 与决策建议。
    3. 将结果缓存到 outputs/cache/cluster_stats.json，供重构任务读取。

评分原则（当前实现）：
    - 不依赖 embedding 语义相似度，完全使用图结构与可解释指标。
    - 先算 base，再乘 gate，最后扣 riskPenalty。
    - 仅给出候选与分级建议，不在本模块直接改写 wiki 内容。
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from kb.paths import KBPaths
from kb.utils.files import atomicWrite
from kb.utils.markdown import extractSourceRefs, extractWikiLinks, parseFrontmatter
from kb.utils.timestamps import utcNowIso

PAGE_REF_RE = re.compile(r"^(?P<domain>[^/]+)/(?P<folder>[^/]+)/(?P<slug>.+)$")
TITLE_ANOMALY_RE = re.compile(r"^(untitled|未命名|new\s*note|\d+)$", re.IGNORECASE)
TOKEN_RE = re.compile(r"[A-Za-z0-9\u4e00-\u9fff]{2,}")
STOPWORDS = {"the", "and", "for", "with", "that", "this", "from", "topic", "concept", "entity", "analysis"}


@dataclass
class Node:
    """图节点：对应一页 wiki 页面。"""

    ref: str
    domain: str
    folder: str
    slug: str
    title: str
    body: str
    links: set[str]


def _normalizeLink(raw: str) -> str:
    """标准化 wiki 链接文本，去除 alias 与锚点。

    处理策略：
        1. 统一路径分隔符为 `/`。
        2. 去除 `[[path|alias]]` 的 `|alias` 部分。
        3. 去除 `#heading` 锚点，保留页面级引用。
    """
    link = raw.strip().replace("\\", "/")
    if "|" in link:
        link = link.split("|", 1)[0]
    if "#" in link:
        link = link.split("#", 1)[0]
    return link.strip()


def _tokenize(text: str) -> list[str]:
    """提取关键词 token（用于 topKeywords 统计）。"""
    return [token.casefold() for token in TOKEN_RE.findall(text) if token.casefold() not in STOPWORDS]


def _pageRefFromPath(paths: KBPaths, path: Path) -> str:
    """把 `wiki/*.md` 绝对路径转换为页面引用，如 `agent/topics/foo`。"""
    rel = path.relative_to(paths.repoRoot / "wiki").as_posix()
    return rel.removesuffix(".md")


def _parseRef(ref: str) -> tuple[str, str, str] | None:
    """解析页面引用为 `(domain, folder, slug)`。"""
    match = PAGE_REF_RE.match(ref)
    if not match:
        return None
    return match.group("domain"), match.group("folder"), match.group("slug")


def _collectNodes(paths: KBPaths) -> dict[str, Node]:
    """扫描 wiki 页面目录，构建图节点。

    Returns:
        key 为 pageRef，value 为 Node（含 title/body/links 等字段）。
    """
    nodes: dict[str, Node] = {}
    for folder in paths.iterDomainPageDirs():
        if not folder.exists():
            continue
        for pagePath in folder.glob("*.md"):
            ref = _pageRefFromPath(paths, pagePath)
            parsed = _parseRef(ref)
            if not parsed:
                continue
            domain, pageFolder, slug = parsed
            metadata, body = parseFrontmatter(pagePath.read_text(encoding="utf-8"))
            rawLinks = extractWikiLinks(body)
            links = {_normalizeLink(item) for item in rawLinks}
            links = {item for item in links if item}
            title = str(metadata.get("title", slug))
            nodes[ref] = Node(
                ref=ref,
                domain=domain,
                folder=pageFolder,
                slug=slug,
                title=title,
                body=body,
                links=links,
            )
    return nodes


def _buildAdjacency(nodes: dict[str, Node]) -> tuple[dict[str, set[str]], set[tuple[str, str]], dict[str, set[str]]]:
    """由节点集合构建图结构。

    Returns:
        1. adjacency：无向邻接表（用于连通分量与簇内度）。
        2. undirectedEdges：无向边集合（用于统计 eIn/eCross）。
        3. outgoing：有向边集合（用于 anchor 一致性等方向性指标）。
    """
    adjacency: dict[str, set[str]] = {ref: set() for ref in nodes}
    undirectedEdges: set[tuple[str, str]] = set()
    outgoing: dict[str, set[str]] = defaultdict(set)
    for ref, node in nodes.items():
        for target in node.links:
            if target not in nodes or target == ref:
                continue
            outgoing[ref].add(target)
            a, b = sorted((ref, target))
            undirectedEdges.add((a, b))
            adjacency[a].add(b)
            adjacency[b].add(a)
    return adjacency, undirectedEdges, outgoing


def _connectedComponents(adjacency: dict[str, set[str]]) -> list[list[str]]:
    """基于 DFS 计算无向图连通分量。"""
    seen: set[str] = set()
    groups: list[list[str]] = []
    for node in adjacency:
        if node in seen:
            continue
        stack = [node]
        component: list[str] = []
        seen.add(node)
        while stack:
            current = stack.pop()
            component.append(current)
            for nxt in adjacency[current]:
                if nxt in seen:
                    continue
                seen.add(nxt)
                stack.append(nxt)
        groups.append(sorted(component))
    return groups


def _safeDiv(a: float, b: float) -> float:
    """安全除法：分母 <= 0 时返回 0。"""
    if b <= 0:
        return 0.0
    return a / b


def _clusterMetrics(
    component: list[str],
    nodes: dict[str, Node],
    adjacency: dict[str, set[str]],
    undirectedEdges: set[tuple[str, str]],
    outgoing: dict[str, set[str]],
) -> dict[str, object]:
    """计算单个簇的结构指标、风险项与 confidence。

    关键定义：
        - densityStd = 2*eIn / (n*(n-1))，图论标准无向密度。
        - stability = eIn / (eIn + eCross)，簇内边占比。
        - crossClusterRatio = eCross / (eIn + eCross)，跨簇边比例。
        - sourceCoverage：簇内带来源追踪页面占比。
        - anchorConsistency：指向 sources/topics 主锚点的一致性。

    评分公式：
        base = 0.45*densityStd + 0.30*stability + 0.20*sourceCoverage + 0.05*anchorConsistency
        confidence = clip(gate * base - riskPenalty, 0, 1)

    风险惩罚项（riskPenalty）：
        - domainMixing：簇内跨域混杂程度（越高越危险）
        - isolation：孤点比例（度为 0 的节点占比）
        - titleAnomaly：标题异常比例（untitled/未命名/纯数字等）
    """
    clusterSet = set(component)
    n = len(component)
    eIn = 0
    eCross = 0
    for a, b in undirectedEdges:
        inA = a in clusterSet
        inB = b in clusterSet
        if inA and inB:
            eIn += 1
        elif inA or inB:
            eCross += 1

    densityStd = _safeDiv(2 * eIn, n * (n - 1)) if n > 1 else 0.0
    stability = _safeDiv(eIn, eIn + eCross)
    crossClusterRatio = _safeDiv(eCross, eIn + eCross)

    # 统计子项：用于可解释的 confidence 组成。
    sourcePages = 0
    anchorCounter: Counter[str] = Counter()
    domainCounter: Counter[str] = Counter()
    isolated = 0
    anomalyTitles = 0
    keywordCounter: Counter[str] = Counter()

    for ref in component:
        node = nodes[ref]
        domainCounter[node.domain] += 1
        degIn = len(adjacency.get(ref, set()) & clusterSet)
        if degIn == 0:
            isolated += 1
        if TITLE_ANOMALY_RE.match(node.slug) or TITLE_ANOMALY_RE.match(node.title.strip()):
            anomalyTitles += 1
        if extractSourceRefs(node.body) or re.search(r"\[\[[^/\]]+/sources/[^/\]]+\]\]", node.body):
            sourcePages += 1

        for tok in _tokenize(f"{node.title} {node.slug}"):
            keywordCounter[tok] += 1

        for target in outgoing.get(ref, set()):
            parsed = _parseRef(target)
            if not parsed:
                continue
            _, folder, _ = parsed
            if folder in {"sources", "topics"}:
                anchorCounter[target] += 1

    sourceCoverage = _safeDiv(sourcePages, n)
    topAnchorCount = sum(count for _, count in anchorCounter.most_common(3))
    anchorConsistency = _safeDiv(topAnchorCount, sum(anchorCounter.values()))
    domainMixing = 1 - _safeDiv(domainCounter.most_common(1)[0][1], n) if domainCounter else 0.0
    isolation = _safeDiv(isolated, n)
    titleAnomaly = _safeDiv(anomalyTitles, n)

    # 风险惩罚：上限 0.15，防止异常项把簇完全“打死”。
    riskPenalty = 0.06 * domainMixing + 0.05 * isolation + 0.04 * titleAnomaly
    riskPenalty = min(max(riskPenalty, 0.0), 0.15)
    if densityStd >= 0.35 and stability >= 0.75:
        riskPenalty *= 0.7

    # gate：保护阈值。小簇、低密度、低稳定性场景会下调分数。
    if n < 8:
        gate = 0.4
    elif densityStd < 0.20:
        gate = 0.5
    elif stability < 0.55:
        gate = 0.6
    else:
        gate = 1.0

    # base：结构强度主分，不引入语义 embedding 分。
    base = 0.45 * densityStd + 0.30 * stability + 0.20 * sourceCoverage + 0.05 * anchorConsistency
    confidence = max(0.0, min(1.0, gate * base - riskPenalty))

    if confidence >= 0.75 and n >= 8 and densityStd >= 0.20:
        decision = "eligible"
    elif confidence >= 0.60:
        decision = "observe"
    else:
        decision = "hold"

    keywords = [word for word, _ in keywordCounter.most_common(8)]
    return {
        "clusterId": f"cluster_{abs(hash(tuple(component))) % 10_000_000:07d}",
        "pageCount": n,
        "pages": component,
        "edgeCountIn": eIn,
        "edgeCountCross": eCross,
        "densityStd": round(densityStd, 6),
        "crossClusterRatio": round(crossClusterRatio, 6),
        "stability": round(stability, 6),
        "sourceCoverage": round(sourceCoverage, 6),
        "anchorConsistency": round(anchorConsistency, 6),
        "riskPenalty": round(riskPenalty, 6),
        "risk": {
            "domainMixing": round(domainMixing, 6),
            "isolation": round(isolation, 6),
            "titleAnomaly": round(titleAnomaly, 6),
        },
        "gate": gate,
        "base": round(base, 6),
        "confidence": round(confidence, 6),
        "decision": decision,
        "topKeywords": keywords,
    }


def computeAndCacheClusterStats(repoRoot: Path) -> Path:
    """计算全库簇统计并写入缓存文件。

    Args:
        repoRoot: 仓库根目录。

    Returns:
        `cluster_stats.json` 的绝对路径。
    """
    paths = KBPaths(repoRoot)
    paths.ensure()
    nodes = _collectNodes(paths)
    adjacency, undirectedEdges, outgoing = _buildAdjacency(nodes)
    components = _connectedComponents(adjacency)
    clusters = [
        _clusterMetrics(component, nodes, adjacency, undirectedEdges, outgoing)
        for component in components
        if component
    ]
    clusters.sort(key=lambda item: (item["confidence"], item["pageCount"]), reverse=True)
    payload = {
        "version": "v1-structure-only",
        "computedAt": utcNowIso(),
        "formula": "confidence = gate * base - riskPenalty",
        "thresholds": {
            "createMinConfidence": 0.75,
            "observeMinConfidence": 0.60,
            "minClusterSize": 8,
            "minDensityStd": 0.20,
            "protectionDensityStd": 0.35,
            "protectionStability": 0.75,
        },
        "clusterCount": len(clusters),
        "nodeCount": len(nodes),
        "clusters": clusters,
    }
    atomicWrite(paths.clusterStatsCache, json.dumps(payload, ensure_ascii=False, indent=2))
    return paths.clusterStatsCache
