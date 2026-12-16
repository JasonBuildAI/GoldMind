"""投资建议技能：三档策略 + 风险提示。

输入由宿主适配层（InvestmentAdviceAnalyzer）按既有取数方法备好后通过
``ctx.params`` 传入 —— 这样测试里替换 `_fetch_*` 的接缝保持不变，而门控、
模型调用、解析、契约归一与记账全部由 harness 运行时负责。
"""
from __future__ import annotations

from typing import Any, Dict

from app.harness.contracts import HarnessContext, ParseOutcome, PromptPlan, SkillSpec
from app.harness.parsing import extract_json_object
from app.harness.skills._templates import INVESTMENT_ADVICE_PROMPT_TEMPLATE
from app.harness.skills.base import PromptSkill
from app.services.advice_contract import advice_has_content, normalize_advice_result

SPEC = SkillSpec(
    id="investment_advice",
    title="投资建议",
    description="基于金价窗口、多空因子、可核实机构预测与新闻生成三档保守策略与风险提示。",
    version="1.0.0",
    tools=("news_window", "price_window", "recent_prices"),
    cache_key="investment_advice",
    temperature=0.7,
)


def default_advice() -> Dict[str, Any]:
    """分析不可用时返回的空结构（不写死任何策略与点位）。"""
    return {
        "market_assessment": {},
        "strategies": [],
        "core_principles": [],
        "risk_warning": "",
        "disclaimer": "",
    }


class InvestmentAdviceSkill(PromptSkill):
    spec = SPEC
    template = INVESTMENT_ADVICE_PROMPT_TEMPLATE

    def prepare(self, ctx: HarnessContext) -> PromptPlan:
        if not ctx.param("has_input", False):
            payload = ctx.param("insufficient_payload")
            return PromptPlan(
                blocked=True,
                blocked_status="blocked:insufficient_data",
                blocked_payload=payload if payload is not None else self.fallback(ctx),
                blocked_reason="多空因子 / 可核实机构预测 / 近期新闻均为空",
            )

        prompt = self.template.format(
            capability_note=ctx.param("capability_note", ""),
            price_block=ctx.param("price_block", ""),
            market_status=ctx.param("market_status", ""),
            prices_content=ctx.param("prices_content", ""),
            bullish_content=ctx.param("bullish_content", "暂无数据"),
            bearish_content=ctx.param("bearish_content", "暂无数据"),
            institution_content=ctx.param("institution_content", "暂无数据"),
            news_content=ctx.param("news_content", ""),
        )
        # 该 prompt 全部由数据组成，没有逐次易变的时间戳 → volatile 为空
        return PromptPlan(prompt=prompt, volatile=())

    def parse(self, response: Any, ctx: HarnessContext) -> ParseOutcome:
        content = getattr(response, "content", "")
        data = extract_json_object(content)
        if data is None:
            return ParseOutcome(
                payload=self.fallback(ctx), parsed_ok=False, has_content=False
            )
        result = normalize_advice_result(data)
        return ParseOutcome(
            payload=result,
            parsed_ok=True,
            has_content=advice_has_content(result),
        )

    def fallback(self, ctx: HarnessContext) -> Dict[str, Any]:
        return default_advice()