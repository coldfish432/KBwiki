# Obsidian 插件与 Bridge 路线图

目标是让 Obsidian 成为知识库的前端工作台，而不是把知识编排逻辑搬进插件本身。

## 当前落点

仓库已经具备两层基础：

- `scripts/kbWatch.py`
  目录监听模式，适合无人值守自动 ingest
- `scripts/kbBridge.py`
  本地 HTTP bridge，适合 Obsidian 插件以产品化方式接入

这两层不是互斥关系：

- watcher 适合后台持续监听 `raw/`
- bridge 适合插件触发单次导入、查看任务状态、展示结果

## 里程碑施工顺序

### Milestone A

让插件成为导入入口：

- 在 Obsidian 中选择 `.md/.txt/.pdf`
- 插件把文件内容发送到本地 bridge
- bridge 写入 `raw/articles|papers|notes`
- bridge 调用现有 orchestrator 跑 ingest

### Milestone B

让插件成为状态面板：

- 展示最近导入任务
- 展示最近编排任务
- 可直接打开生成的 `sources/<slug>.md`
- 可展示失败原因和报告路径

### Milestone C

让 bridge 成为稳定的本地应用接口：

- 统一所有插件操作都走 HTTP API
- watcher 成为可选后台模式，而不是唯一入口
- 后续可以接：
  - 重试任务
  - 批量导入
  - lint / query 触发
  - 审核面板

## 当前 Bridge API

### `GET /health`

返回 bridge 健康状态、runner、队列长度、仓库根目录。

### `POST /ingest/import`

请求体：

```json
{
  "fileName": "example.pdf",
  "contentBase64": "<base64>",
  "category": "papers"
}
```

行为：

- 把文件写入 `raw/<category>/`
- 创建 ingest job
- 异步执行 orchestrator + Codex 流程

### `GET /jobs/recent?limit=8`

返回本次 bridge 会话中最近导入的 job。

### `GET /jobs/<jobId>`

返回单个导入 job 的运行状态。

### `GET /tasks/recent?limit=8`

返回仓库里的最近任务状态，来源于 `tasks/`。

## Obsidian 插件位置

插件已放在：

- [wiki/.obsidian/plugins/kb-bridge/manifest.json](/d:/Mycode/wiki/wiki/.obsidian/plugins/kb-bridge/manifest.json)
- [wiki/.obsidian/plugins/kb-bridge/main.js](/d:/Mycode/wiki/wiki/.obsidian/plugins/kb-bridge/main.js)
- [wiki/.obsidian/plugins/kb-bridge/styles.css](/d:/Mycode/wiki/wiki/.obsidian/plugins/kb-bridge/styles.css)

当前功能：

- 打开 `KB Workspace` 侧边栏
- `Tasks` 模式：
  - 导入或拖入 raw 文件并触发流程
  - 以消息流展示任务状态
  - 打开来源页
- `Chat` 模式：
  - 基于当前 wiki 回答问题
  - 展示对话消息流
  - 把最近一次回答沉淀为 `analysis` 或 `comparison` 页面

## 运行方式

先启动 bridge：

```bash
scripts\startKbBridge.cmd
```

或：

```bash
python scripts/kbBridge.py --runner local
```

然后在 Obsidian 中：

1. 打开 `Settings -> Community plugins`
2. 打开 `Installed plugins`
3. 启用 `KB Bridge`
4. 执行命令：
   - `KB Bridge: 打开 KB Workspace 侧边栏`

## 下一步建议

为了真正达到方案 C 的产品化效果，下一阶段应该继续补：

- bridge 持久化 job 历史
- `POST /tasks/<id>/retry`
- `POST /lint/run`
- `POST /query/run`
- 插件内查看 run report
- 插件内区分 `articles / papers / notes`
