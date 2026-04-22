# Obsidian 使用说明

## 目标

在 Obsidian 侧边栏中直接：

- 导入 raw 文件
- 触发 ingest 流程
- 查看当前任务状态
- 触发“整理知识结构”任务

## 组件关系

- Obsidian 插件：`wiki/.obsidian/plugins/kb-bridge/`
- 本地服务：`scripts/kbBridge.py`
- 快速启动：`scripts/startKbBridge.cmd`

插件只负责 UI 与调用本地 HTTP bridge；业务逻辑仍在 Python 后端。

## 启动步骤

1. 启动 bridge：

```bash
scripts\startKbBridge.cmd
```

或：

```bash
python scripts/kbBridge.py --runner local
```

2. Obsidian 打开 `wiki/` 作为 vault。
3. 启用社区插件 `KB Bridge`。
4. 打开命令面板执行：`KB Bridge: 打开知识库工作台侧边栏`。

## 支持的导入格式

侧边栏“导入原始文件”支持：

- `md/txt/pdf`
- `docx/pptx/xlsx/xls`
- `eml/html/htm`
- 音频：`wav/mp3/m4a/mp4/flac/aiff`
- YouTube：上传一个仅包含 YouTube 链接的 `.url/.txt/.md` 文件

导入后统一走 MarkItDown 转 Markdown，再进入 wiki agent 流程。

## 常见问题

### 1) 读取整理状态失败 / Not found

通常是 bridge 未启动或实例不一致。处理：

1. 在侧边栏点击“重启 Bridge”
2. 再点击“检测 Bridge”
3. 状态显示“在线”后再触发整理

### 2) 音频无法转写

请确认：

- 已安装 `speechrecognition`、`pydub`
- 系统可用 `ffmpeg`

### 3) 系统盘空间不足导致安装或测试失败

先把临时目录切到其他盘：

```powershell
$env:TEMP='D:\temp'
$env:TMP='D:\temp'
```

