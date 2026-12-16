"""市场综合总结技能：把多空因子、机构预测与新闻汇总成结构化结论。"""
from __future__ import annotations

from typing import Any, Dict

from app.harness.contracts import HarnessContext, ParseOutcome, PromptPlan, SkillSpec
from app.harness.parsing import extract_json_object
from app.harness.skills._templates import MARKET_SUMMARY_PROMPT_TEMPLATE
from app.harness.skills.base import PromptSkill
from app.services.analysis_input import CAPABILITY_NOTE
from app.services.claim_guard import (
    has_analysis_content,
    sanitize_institution_claims,
    usable_institution_predictions,
)
from app.services.news_service import NEWS_PROMPT_LIMIT, format_news_for_prompt

SPEC = SkillSpec(
    id="market_summary",
    title="市场总结",
    description="汇总市场状态、多空因子、可核实机构预测与新闻，生成综合判断与机构目标价摘要。",
    version="1.0.0",
    tools=(),
    cache_key="market_summary",
    temperature=0.7,
)


def default_analysis() -> Dict[str, Any]:
    """分析不可用时返回的空结构（不写死机构目标价或当前价）。"""
    return {
        "core_bullish_logic": [],
        "main_risks": [],
        "market_consensus": [],
        "institution_targets": [],
        "current_price": None,
        "comprehensive_judgment": {},
        "core_view": "",
        "investment_recommendation": "",
        "confidence_level": "",
        "time_horizon": "",
    }


def build_analysis_prompt(
    market_status: str,
    bullish_factors: list,
    bearish_factors: list,
    institution_predictions: list,
    recent_news: list | None = None,
) -> str:
    """构建市场总结提示词（原 MarketSummaryAnalyzer._build_analysis_prompt 的实现）。"""
    bullish_text = "\n".join([
        f"- {factor.get('title', '')}: {factor.get('description', '')} (影响强度: {factor.get('impact', '中')})"
        for factor in (bullish_factors or [])[:8]
    ]) if bullish_factors else "暂无数据"

    bearish_text = "\n".join([
        f"- {factor.get('title', '')}: {factor.get('description', '')} (影响强度: {factor.get('impact', '中')})"
        for factor in (bearish_factors or [])[:8]
    ]) if bearish_factors else "暂无数据"

    usable_institutions = usable_institution_predictions(institution_predictions)
    institution_text = "\n".join([
        f"- {pred.get('name', '')}: 目标价${pred.get('target_price', 'N/A')}, "
        f"评级: {pred.get('rating', 'N/A')}, 时间框架: {pred.get('timeframe', 'N/A')}, "
        f"理由: {pred.get('reasoning', 'N/A')[:100]}..."
        for pred in usable_institutions[:6]
    ]) if usable_institutions else "暂无数据"

    news_text = (
        format_news_for_prompt(recent_news, limit=NEWS_PROMPT_LIMIT)
        if recent_news
        else "暂无数据"
    )

    return MARKET_SUMMARY_PROMPT_TEMPLATE.format(
        capability_note=CAPABILITY_NOTE,
        market_status=market_status,
        bullish_text=bullish_text,
        bearish_text=bearish_text,
        institution_text=institution_text,
        news_text=news_text,
    )


class MarketSummarySkill(PromptSkill):
    spec = SPEC
    template = MARKET_SUMMARY_PROMPT_TEMPLATE

    def prepare(self, ctx: HarnessContext) -> PromptPlan:
        prompt = build_analysis_prompt(
            ctx.param("market_status", ""),
            ctx.param("bullish_factors") or [],
            ctx.param("bearish_factors") or [],
            ctx.param("institution_predictions") or [],
            ctx.param("recent_news") or [],
        )
        return PromptPlan(prompt=prompt, volatile=())

    def parse(self, response: Any, ctx: HarnessContext) -> ParseOutcome:
        content = getattr(response, "content", "")
        data = extract_json_object(content)
        if data is None:
            return ParseOutcome(
                payload=self.fallback(ctx), parsed_ok=False, has_content=False
            )
        # 指纹判据看的是「解析出的原始结果」；再按机构数据诚实性规则清洗后返回
        has_content = has_analysis_content(data)
        cleaned = sanitize_institution_claims(
            data, ctx.param("institution_predictions") or []
        )
        return ParseOutcome(payload=cleaned, parsed_ok=True, has_content=has_content)

    def fallback(self, ctx: HarnessContext) -> Dict[str, Any]:
        return default_analysis()