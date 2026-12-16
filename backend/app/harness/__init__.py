"""GoldMind Harness —— 一切分析能力都跑在同一个运行时上的可插拔架构。

固定内核（不随能力增减而改）：
    - 输入指纹与每日调用预算门控（app.services.llm_gate）
    - 模型网关（app.harness.gateway：唯一真实调用 LLM 的入口）
    - 运行账本（app.harness.ledger：追加式运行记录）
    - 不可变代际快照（app.harness.registry.Generation）

可替换能力（声明式贡献）：
    - 技能（app.harness.skills）：每个分析能力只声明 prompt / 校验 / 降级形状，
      不再各自实现门控、重试、解析、记账那一大段重复代码
    - 工具（app.harness.tools）：新闻窗口、价格上下文、价格窗口、近 N 日价格

设计借鉴 Hearth OS 的 harness 架构：固定内核 + 声明式能力 + 不可变代际 +
运行账本；区别在于 GoldMind 的「运行」是单轮结构化分析（默认不设工具循环），
保证每条结论的输入、模型、指纹与结果都可追溯。
"""
from __future__ import annotations

from app.harness.contracts import (
    Generation,
    HarnessContext,
    ParseOutcome,
    PromptPlan,
    RunRecord,
    SkillSpec,
    ToolSpec,
)

__all__ = [
    "Generation",
    "HarnessContext",
    "ParseOutcome",
    "PromptPlan",
    "RunRecord",
    "SkillSpec",
    "ToolSpec",
    "get_registry",
    "get_runtime",
    "get_generation",
]


def get_registry():
    """返回进程级技能注册表（首次调用时注册全部内置技能）。"""
    from app.harness.registry import get_registry as _get

    return _get()


def get_runtime():
    """返回进程级 harness 运行时。"""
    from app.harness.registry import get_runtime as _get

    return _get()


def get_generation():
    """返回当前不可变代际快照（清单 + 内容哈希）。"""
    from app.harness.registry import get_generation as _get

    return _get()