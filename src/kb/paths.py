"""src/kb/paths.py
----------------------------------------
模块用途：仓库路径约定与目录定位工具，统一管理项目内路径。
主要职责：
    1. 集中定义 raw/wiki/tasks/outputs 等目录规则。
    2. 提供 domain/pageType 级路径推导函数。
输入输出：输入：repoRoot、domain、pageType。输出：Path 对象集合。
边界约束：避免硬编码散落；新增目录规则需在此集中维护。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path


class KBPaths:
    def __init__(self, repoRoot: Path) -> None:
        self.repoRoot = repoRoot
        self.raw = repoRoot / "raw"
        self.rawPapers = self.raw / "papers"
        self.rawArticles = self.raw / "articles"
        self.rawNotes = self.raw / "notes"
        self.rawAssets = self.raw / "assets"
        self.wiki = repoRoot / "wiki"
        self.meta = self.wiki / "_meta"
        self.index = self.wiki / "index.md"
        self.rootHub = self.wiki / "知识库总览.md"
        self.log = self.wiki / "log.md"
        self.overview = self.wiki / "overview.md"
        self.general = self.domainRoot("general")
        self.sources = self.pageDir("general", "source")
        self.topics = self.pageDir("general", "topic")
        self.concepts = self.pageDir("general", "concept")
        self.entities = self.pageDir("general", "entity")
        self.comparisons = self.pageDir("general", "comparison")
        self.analyses = self.pageDir("general", "analysis")
        self.schemas = repoRoot / "schemas"
        self.agents = self.schemas / "AGENTS.md"
        self.pageSchemas = self.schemas / "page_schemas"
        self.taskTemplates = self.schemas / "task_templates"
        self.tasks = repoRoot / "tasks"
        self.taskPending = self.tasks / "pending"
        self.taskRunning = self.tasks / "running"
        self.taskCompleted = self.tasks / "completed"
        self.taskFailed = self.tasks / "failed"
        self.scripts = repoRoot / "scripts"
        self.outputs = repoRoot / "outputs"
        self.outputIngest = self.outputs / "ingest"
        self.outputQuery = self.outputs / "query"
        self.outputLint = self.outputs / "lint"
        self.outputDiffs = self.outputs / "diffs"
        self.outputLogs = self.outputs / "logs"
        self.outputCache = self.outputs / "cache"
        self.outputBridge = self.outputs / "bridge"
        self.clusterStatsCache = self.outputCache / "cluster_stats.json"
        self.tests = repoRoot / "tests"

    def domainRoot(self, domain: str) -> Path:
        return self.wiki / domain

    def metaDomainRoot(self, domain: str) -> Path:
        return self.meta / domain

    def metaSources(self, domain: str) -> Path:
        return self.metaDomainRoot(domain) / "sources"

    def metaSourcePage(self, domain: str, sourceSlug: str) -> Path:
        return self.metaSources(domain) / f"{sourceSlug}.md"

    def domainIndex(self, domain: str) -> Path:
        return self.domainRoot(domain) / "index.md"

    def domainHub(self, domain: str) -> Path:
        return self.domainRoot(domain) / f"{domain}领域总览.md"

    def pageDir(self, domain: str, pageType: str) -> Path:
        folderName = {
            "source": "sources",
            "topic": "topics",
            "concept": "concepts",
            "entity": "entities",
            "comparison": "comparisons",
            "analysis": "analyses",
        }[pageType]
        return self.domainRoot(domain) / folderName

    def listDomains(self, *, includeGeneral: bool = True) -> list[str]:
        reservedDirs = {
            ".obsidian",
            ".trash",
            "outputs",
            "sources",
            "topics",
            "concepts",
            "entities",
            "comparisons",
            "analyses",
            "_meta",
        }
        domains: set[str] = set()
        if self.wiki.exists():
            for child in self.wiki.iterdir():
                if not child.is_dir() or child.name in reservedDirs:
                    continue
                if child.name == "general":
                    domains.add("general")
                    continue
                if any((child / folder).exists() for folder in ("sources", "topics", "concepts", "entities", "comparisons", "analyses")):
                    domains.add(child.name)
        if includeGeneral:
            domains.add("general")
        return sorted(domains)

    def iterDomainPageDirs(self) -> list[Path]:
        result: list[Path] = []
        for domain in self.listDomains():
            for pageType in ("source", "topic", "concept", "entity", "comparison", "analysis"):
                result.append(self.pageDir(domain, pageType))
        return result

    def findSourcePage(self, sourceSlug: str) -> Path | None:
        for domain in self.listDomains():
            candidate = self.pageDir(domain, "source") / f"{sourceSlug}.md"
            if candidate.exists():
                return candidate
        legacy = self.wiki / "sources" / f"{sourceSlug}.md"
        if legacy.exists():
            return legacy
        return None

    def ensure(self) -> None:
        for path in (
            self.rawPapers,
            self.rawArticles,
            self.rawNotes,
            self.rawAssets,
            self.wiki / "sources",
            self.wiki / "topics",
            self.wiki / "concepts",
            self.wiki / "entities",
            self.wiki / "comparisons",
            self.wiki / "analyses",
            self.meta,
            self.metaSources("general"),
            self.sources,
            self.topics,
            self.concepts,
            self.entities,
            self.comparisons,
            self.analyses,
            self.schemas,
            self.pageSchemas,
            self.taskTemplates,
            self.taskPending,
            self.taskRunning,
            self.taskCompleted,
            self.taskFailed,
            self.scripts,
            self.outputIngest,
            self.outputQuery,
            self.outputLint,
            self.outputDiffs,
            self.outputLogs,
            self.outputCache,
            self.outputBridge,
            self.tests,
        ):
            path.mkdir(parents=True, exist_ok=True)
