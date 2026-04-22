"""src/kb/tasks/taskLoader.py
----------------------------------------
模块用途：任务文件模型与读写层，实现 pending/running/completed 流转。
主要职责：
    1. 定义任务数据结构与序列化规则。
    2. 提供任务文件加载、写入与状态迁移能力。
输入输出：输入：任务 markdown/json 文本。输出：任务模型或状态文件。
边界约束：写入需原子化并保留可追踪字段（时间戳、状态、来源）。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from pathlib import Path

from kb.models import TaskRecord
from kb.utils.markdown import parseFrontmatter


def loadTask(taskPath: Path) -> TaskRecord:
    metadata, _ = parseFrontmatter(taskPath.read_text(encoding="utf-8"))
    task = TaskRecord.model_validate(metadata)
    task.taskPath = taskPath.as_posix()
    return task
