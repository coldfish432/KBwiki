"""src/kb/llm/provider.py
----------------------------------------
模块用途：LLM 抽象与提供方适配层，统一模型调用接口。
主要职责：
    1. 定义基础协议，屏蔽不同后端调用差异。
    2. 提供 provider 级封装与异常处理。
输入输出：输入：prompt、上下文、运行配置。输出：模型响应文本或结构化结果。
边界约束：调用失败需可定位；不要在底层吞掉关键错误。
维护建议：注释优先解释设计意图与取舍；接口变更时同步更新调用方与测试。"""









from __future__ import annotations

from kb.config import Settings


class StubLLMClient:
    def complete(self, systemPrompt: str, userPrompt: str) -> str:
        return (
            "Stub provider in use. Business logic should rely on deterministic "
            "fallbacks unless a real provider is implemented."
        )


def buildLlmClient(settings: Settings) -> StubLLMClient:
    return StubLLMClient()
