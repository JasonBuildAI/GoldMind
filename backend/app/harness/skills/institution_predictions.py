"""机构观点技能：从窗口新闻中提取四大投行最近一次可核实预测。

同时提供「机构相关新闻预选」的纯函数（原 ``_select_news_for_institutions``），
供服务适配层与技能共用一份实现。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from app.harness.contracts import HarnessContext, ParseOutcome, PromptPlan, SkillSpec
from app.harness.parsing import extract_json_object
from app.harness.skills._templates import INSTITUTION_PROMPT_TEMPLATE
from app.harness.skills.base import PromptSkill
from app.services.analysis_input import CAPABILITY_NOTE
from app.services.news_service import format_news_for_prompt
from app.utils import timeutil

# 命中这些关键词的「较早新闻」会被追加进预选（机构名 / 目标价语义）。
INSTITUTION_KEYWORDS: Tuple[str, ...] = (
    "高盛", "瑞银", "摩根士丹利", "花旗",
    "goldman", "ubs", "morgan", "citi",
    "目标价", "目标价格", "上调", "下调",
    "price target", "target price", "forecast",
)

SPEC = SkillSpec(
    id="institution_predictions",
    title="机构观点",
    description="扫描配置窗口内的新闻，提取高盛 / 瑞银 / 摩根士丹利 / 花旗最近一次可核实目标价。",
    version="1.0.0",
    tools=("news_window",),
    cache_key="institution_predictions",
    temperature=0.7,
)


def default_predictions() -> Dict[str, Any]:
    """分析不可用时返回的空结构（不写死任何机构目标价）。"""
    return {
        "institutions": [],
        "analysis_summary": "",
        "last_updated": timeutil.now_str(),
    }


def select_news_for_institutions(
    news: List[Dict[str, Any]],
    *,
    recent_limit: int = 15,
    keyword_limit: int = 15,
) -> List[Dict[str, Any]]:
    """最近 15 条 + 最多 15 条命中机构名/目标价关键词的较早条目。"""
    if not news:
        return []

    ordered = sorted(
        news, key=lambda item: item.get("published_at") or datetime.min, reverse=True
    )
    selected: List[Dict[str, Any]] = list(ordered[:recent_limit])

    extra = 0
    for item in ordered[recent_limit:]:
        if extra >= keyword_limit:
            break
        text = f"{item.get('title') or ''} {item.get('summary') or ''}".lower()
        if not any(keyword in text for keyword in INSTITUTION_KEYWORDS):
            continue
        selected.append(item)
        extra += 1

    return selected


class InstitutionPredictionsSkill(PromptSkill):
    spec = SPEC
    template = INSTITUTION_PROMPT_TEMPLATE

    def prepare(self, ctx: HarnessContext) -> PromptPlan:
        window_days = int(ctx.param("lookback_days", 30) or 30)
        window_days = max(1, window_days)

        packet = ctx.tool("news_window", hours=window_days * 24)
        selected = select_news_for_institutions(packet["items"])

        if selected:
            news_content = format_news_for_prompt(selected, limit=30)
        else:
            # 数据库没有新闻：调用宿主提供的 RSS 兜底（测试可替换该回调）
            fetcher = ctx.param("web_news_fetcher")
            web_news = []
            if callable(fetcher):
                try:
                    web_news = fetcher() or []
                except Exception as exc:  # noqa: BLE001
                    logger.error(f"[InstitutionPredictions] 联网兜底新闻失败：{exc}")
            if web_news:
                news_content = format_news_for_prompt(web_news)
            else:
                # 没有任何新闻可依据 —— 不调 LLM（红线第 1 条）
                logger.warning(
                    f"[InstitutionPredictions] 最近 {window_days} 天内没有任何新闻，"
                    "不调用 LLM（没有依据可分析）"
                )
                return PromptPlan(
                    blocked=True,
                    blocked_status="blocked:no_news",
                    blocked_payload=self.fallback(ctx),
                    blocked_reason=f"最近 {window_days} 天内没有任何新闻",
                )

        current_time = timeutil.now_str()
        prompt = self.template.format(
            news_content=news_content,
            capability_note=CAPABILITY_NOTE,
            current_time=current_time,
            lookback_days=window_days,
        )
        return PromptPlan(prompt=prompt, volatile=(current_time,))

    def parse(self, response: Any, ctx: HarnessContext) -> ParseOutcome:
        content = getattr(response, "content", "")
        data = extract_json_object(content)
        if data is None:
            return ParseOutcome(
                payload=self.fallback(ctx), parsed_ok=False, has_content=False
            )
        data["data_source"] = "news_scan"
        return ParseOutcome(
            payload=data,
            parsed_ok=True,
            has_content=bool(data.get("institutions")),
        )

    def fallback(self, ctx: HarnessContext) -> Dict[str, Any]:
        return default_predictions()