Execute this repository-local knowledge base task.

Rules:
- Follow the task exactly.
- Respect schemas/AGENTS.md.
- Do not modify raw/.
- Only write to allowed write paths.
- Write all newly produced wiki prose in Simplified Chinese.
- Even if the source is in English or another language, the wiki output must be in Chinese.
- Proper nouns, model names, paper titles, and source identifiers may remain in the original language when needed for traceability.
- For topic/concept/entity/analysis/comparison pages, when a Chinese page title exists, use that Chinese title as the note filename as well.
- Source pages may keep sourceSlug-style filenames for traceability, but their frontmatter title and page H1 should still be Chinese.
- Keep the markdown Obsidian-compatible.
- After finishing, provide a short summary of changed files and why they changed.

Task metadata:
- taskId: {taskId}
- taskType: {taskType}
- sourceSlug: {sourceSlug}
- rawPath: {rawPath}

Allowed read paths:
{allowedReadPaths}

Allowed write paths:
{allowedWritePaths}

Required outputs:
{requiredOutputs}

Constraints:
{constraints}

Done definition:
{doneDefinition}

