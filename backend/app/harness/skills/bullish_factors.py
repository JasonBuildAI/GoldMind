"""看涨因子技能：声明契约 + prompt 装配 + 结构校验。

服务的 Analyzer 只保留「取数 / 缓存 / 落库」的宿主职责；门控、模型调用、
解析、记账全部交给 harness 运行时。
"""
from __future__ import annotations

from typing import Any, Dict

from loguru import logger

from app.harness.contracts import HarnessContext, ParseOutcome, PromptPlan, SkillSpec
from app.harness.parsing import extract_json_object
from app.harness.skills._templates import BULLISH_PROMPT_TEMPLATE
from app.harness.skills.base import PromptSkill
from app.services.analysis_input import CAPABILITY_NOTE
from app.services.factor_validation import validate_factor_response
from app.services.news_service import format_news_for_prompt
from app.utils import timeutil

SPEC = SkillSpec(
    id="bullish_factors",
    title="看涨因子",
    description="从 24 小时新闻与金价上下文提炼最多 5 条有新闻支撑的看涨因子。",
    version="1.0.0",
    tools=("news_window", "price_context"),
    cache_key="bullish_factors",
    temperature=0.7,
)


def default_factors() -> Dict[str, Any]:
    """LLM 不可用 / 输出无法解析 / 没有任何新闻时的空结构（绝不编内容）。"""
    return {
        "bullish_factors": [],
        "analysis_summary": "",
        "last_updated": timeutil.now_str(),
    }


class BullishFactorsSkill(PromptSkill):
    spec = SPEC
    template = BULLISH_PROMPT_TEMPLATE

    def prepare(self, ctx: HarnessContext) -> PromptPlan:
        packet = ctx.tool("news_window", hours=24)
        news = packet["items"]

        if news:
            news_content = packet["block"]
        else:
            # 数据库没有新闻：调用宿主提供的 RSS 兜底（测试可替换该回调）
            fetcher = ctx.param("web_news_fetcher")
            web_news = []
            if callable(fetcher):
                try:
                    web_news = fetcher() or []
                except Exception as exc:  # noqa: BLE001
                    logger.error(f"[BullishFactors] 联网兜底新闻失败：{exc}")
            if web_news:
                news_content = format_news_for_prompt(web_news)
            else:
                # 一点新闻都没有 —— 不调 LLM（没有依据可分析，见产品红线 1）
                logger.warning(
                    "[BullishFactors] 24 小时内没有任何新闻，"
                    "不调用 LLM（没有依据可分析）"
                )
                return PromptPlan(
                    blocked=True,
                    blocked_status="blocked:no_news",
                    blocked_payload=self.fallback(ctx),
                    blocked_reason="24 小时内没有任何新闻",
                )

        gold_data = ctx.tool("price_context")
        current_time = timeutil.now_str()
        prompt = self.template.format(
            current_price=gold_data["current_price"] if gold_data else "暂无数据",
            price_change=gold_data["price_change"] if gold_data else "暂无数据",
            window_change=gold_data["window_change"] if gold_data else "暂无数据",
            window_label=gold_data["window_label"] if gold_data else "窗口数据不足",
            news_content=news_content,
            capability_note=CAPABILITY_NOTE,
            current_time=current_time,
        )
        # 解析阶段做数字引用校验要用同一份新闻原文
        ctx.params["_news_content"] = news_content
        return PromptPlan(prompt=prompt, volatile=(current_time,))

    def parse(self, response: Any, ctx: HarnessContext) -> ParseOutcome:
        content = getattr(response, "content", "")
        data = extract_json_object(content)
        if data is None:
            return ParseOutcome(
                payload=self.fallback(ctx), parsed_ok=False, has_content=False
            )
        cleaned, dropped = validate_factor_response(
            data,
            side="bullish",
            reference_text=ctx.param("_news_content", ""),
        )
        if dropped:
            logger.warning(f"[BullishFactors] 输出校验丢弃 {len(dropped)} 条: {dropped}")
        return ParseOutcome(
            payload=cleaned,
            parsed_ok=True,
            has_content=bool(cleaned.get("bullish_factors")),
        )

    def fallback(self, ctx: HarnessContext) -> Dict[str, Any]:
        return default_factors()