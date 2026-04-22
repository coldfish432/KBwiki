# Karpathy KB（Codex as Kernel）

本仓库是一个 `local-first`、`markdown-first` 的中文知识库系统：

- `raw/` 存放原始输入（不可变真源）
- `wiki/` 存放结构化知识页（可持续维护）
- Python 负责任务编排
- Codex 负责在约束下执行知识更新
- Obsidian 用于可视化与交互

## 核心能力

- 从原始文件导入并自动生成/更新 wiki
- 自动维护索引、日志、关联链接
- 支持按知识大类重构（domain 聚类）
- Obsidian 侧边栏直接触发导入与整理任务

## 文件类型支持（MarkItDown）

解析链路已统一为 MarkItDown，支持：

- `docx`
- `pptx`
- `xlsx`
- `xls`
- `eml`
- `html/htm`
- 音频（如 `wav/mp3/m4a/mp4/flac/aiff`）
- YouTube（通过上传仅包含 YouTube 链接的 `.url/.txt/.md` 文件）
- `md/txt/pdf`

最终都会被转换为 Markdown，再进入 wiki 处理链路。

## 目录

- `src/kb/`：核心逻辑
- `scripts/`：命令行入口
- `wiki/`：知识库目录（Obsidian Vault）
- `tasks/`：任务状态（pending/running/completed/failed）
- `outputs/`：日志、报告、bridge 状态
- `third_party/markitdown/`：MarkItDown 源码（已克隆）
- `third_party/pydeps/`：本地依赖目录（可选）

## 快速开始

1. 初始化目录

```bash
python scripts/kbInit.py
```

2. 启动本地 Bridge（供 Obsidian 插件调用）

```bash
scripts\startKbBridge.cmd
```

或：

```bash
python scripts/kbBridge.py --runner local
```

3. 在 Obsidian 打开 `wiki/` 目录作为 Vault，并启用 `KB Bridge` 插件。

## 命令行

```bash
python scripts/kbIngest.py --source raw/articles/sample.pdf --runner local
python scripts/kbWatch.py --runner local
python scripts/kbQuery.py --question "总结 instruction tuning 的关键点"
python scripts/kbLint.py --fix-suggestions
```

## MarkItDown 安装说明

本项目已集成 MarkItDown 解析器。建议安装方式：

```bash
pip install -e third_party/markitdown/packages/markitdown --no-deps
```

然后按需安装格式依赖（避免一次性安装过重）：

```bash
pip install markdownify pdfplumber mammoth openpyxl xlrd pydub speechrecognition youtube-transcript-api
```

如本机系统盘空间紧张，可把临时目录指向其他盘后再安装（Windows）：

```powershell
$env:TEMP='D:\temp'
$env:TMP='D:\temp'
```

> 说明：音频转写可能需要系统安装 `ffmpeg`。

## 测试

```bash
python -m pytest -q
```

若系统盘空间较小，先设置临时目录：

```powershell
$env:TEMP='D:\temp'
$env:TMP='D:\temp'
python -m pytest -q
```

## 从 GitHub 克隆后可直接使用（无需改代码）

1. 克隆仓库并拉取子模块：
```bash
git clone --recurse-submodules https://github.com/coldfish432/KBwiki.git
cd KBwiki
```

如果已经克隆过但未带子模块：
```bash
git submodule update --init --recursive
```

2. 安装 Python 依赖（建议在虚拟环境中）：
```bash
pip install -e third_party/markitdown/packages/markitdown --no-deps
pip install markdownify pdfplumber mammoth openpyxl xlrd pydub speechrecognition youtube-transcript-api pyyaml pydantic pytest
```

3. 初始化目录并启动：
```bash
python scripts/kbInit.py
python scripts/kbBridge.py --runner local
```

4. 在 Obsidian 中打开 `wiki/` 目录，启用 `KB Bridge` 插件即可导入文件并触发流程。
