"""内置技能声明。

这个包刻意保持轻量：``register_builtin_skills`` 里才逐个导入具体技能模块，
避免「导入某个服务 → 触发包初始化 → 又回头导入该服务」的循环。
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from app.harness.registry import SkillRegistry


def register_builtin_skills(registry: "SkillRegistry") -> None:
    """把 GoldMind 的全部内置分析技能注册进注册表。"""
    from app.harness.skills.bearish_factors import BearishFactorsSkill
    from app.harness.skills.bullish_factors import BullishFactorsSkill
    from app.harness.skills.institution_predictions import InstitutionPredictionsSkill
    from app.harness.skills.investment_advice import InvestmentAdviceSkill
    from app.harness.skills.market_summary import MarketSummarySkill
    from app.harness.skills.news_translation import NewsTranslationSkill

    for skill_cls in (
        BullishFactorsSkill,
        BearishFactorsSkill,
        InstitutionPredictionsSkill,
        InvestmentAdviceSkill,
        MarketSummarySkill,
        NewsTranslationSkill,
    ):
        registry.register(skill_cls())


__all__ = ["register_builtin_skills"]