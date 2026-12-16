"""投资建议响应契约：形状归一 + 内容判据（服务与技能共用的中立模块）。"""
from __future__ import annotations

from typing import Any, Dict

# 响应契约要求的顶层键与缺省值（schemas/analysis_ai.InvestmentAdviceAIResponse）。
ADVICE_CONTRACT_DEFAULTS: Dict[str, Any] = {
    "market_assessment": {},
    "strategies": [],
    "core_principles": [],
    "risk_warning": "",
    "disclaimer": "",
}


def normalize_advice_result(result: Any) -> Dict[str, Any]:
    """把模型（或缓存）结果补齐到响应契约的形状；缺字段给空值，不编内容。

    模型漏吐 `disclaimer`（截断重试后的输出没带全键）时，缓存里就会一直缺这个键，
    响应模型校验失败，接口整个 500。这里只做形状归一，不填充任何具体数字或文案。
    """
    if not isinstance(result, dict):
        return dict(ADVICE_CONTRACT_DEFAULTS)
    normalized = dict(result)
    for key, default in ADVICE_CONTRACT_DEFAULTS.items():
        value = normalized.get(key)
        if isinstance(default, dict) and not isinstance(value, dict):
            normalized[key] = {}
        elif isinstance(default, list) and not isinstance(value, list):
            normalized[key] = []
        elif isinstance(default, str) and not isinstance(value, str):
            normalized[key] = "" if value is None else str(value)
    return normalized


def advice_has_content(result: Dict[str, Any]) -> bool:
    """是否真的产出了可展示的策略内容（空结构按失败处理，下轮重试）。"""
    return bool(
        result.get("market_assessment")
        or result.get("strategies")
        or result.get("risk_warning")
    )


__all__ = ["ADVICE_CONTRACT_DEFAULTS", "normalize_advice_result", "advice_has_content"]