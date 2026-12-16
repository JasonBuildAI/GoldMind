"""机构数据的诚实性守卫（从 market_summary_service 拆出的中立模块）。

市场总结技能（``app.harness.skills.market_summary``）在解析阶段也要用这些
纯函数；把它们放在这里，技能与服务两边都能 import，不形成循环依赖。

规则本身不变：
- 占位行（无目标价、无日期、占位理由）不算机构数据；
- 机构数据缺失时清掉模型输出里的机构判断；有数据时只保留可核实机构；
- 输出「有没有实质内容」的判据，供输入指纹门控决定是否记账。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.services.institution_prediction_service import (
    INSTITUTIONS,
    _normalize_text,
    match_institution,
    usable_institution_predictions,
)

# 泛指机构的词：无法映射到具体机构时也按「不可核实」处理。
# 「机构」从严保留在表内：宁可少展示一条要点，不展示无法核实的机构判断。
GENERIC_INSTITUTION_TERMS = ("投行", "机构", "华尔街", "wall street")


def _text_of(item: Any) -> str:
    """把要点条目（字符串 / 字典 / 列表）拼成可扫描的文本。"""
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        return " ".join(_text_of(value) for value in item.values())
    if isinstance(item, (list, tuple)):
        return " ".join(_text_of(value) for value in item)
    return "" if item is None else str(item)


def has_analysis_content(result: Any) -> bool:
    """LLM 综合总结是否真的产出了可展示内容。

    解析失败时返回的是**空**壳。空壳若照样进指纹门控，会被缓存并跳过到
    输入变化为止，用户侧表现就是「今日结论一直是空的」。
    """
    if not isinstance(result, dict):
        return False
    for key in (
        "core_bullish_logic",
        "main_risks",
        "market_consensus",
        "institution_targets",
        "comprehensive_judgment",
    ):
        if result.get(key):
            return True
    for key in ("core_view", "investment_recommendation"):
        if str(result.get(key) or "").strip():
            return True
    return False


def _alias_matcher(alias: str):
    """把注册表别名编译成扫描器；两字母拉丁缩写不参与（误报多于收益）。"""
    normalized = _normalize_text(alias)
    has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in normalized)
    if not normalized or (not has_cjk and len(normalized) < 3):
        return None
    if has_cjk:
        return ("substring", normalized)
    return ("regex", re.compile(rf"(?<![a-z0-9]){re.escape(normalized)}(?![a-z0-9])"))


def _build_institution_alias_matchers():
    matchers = []
    for inst in INSTITUTIONS:
        for alias in inst.aliases:
            matcher = _alias_matcher(alias)
            if matcher is not None:
                matchers.append((matcher[0], matcher[1], inst.key))
    return tuple(matchers)


_INSTITUTION_ALIAS_MATCHERS = _build_institution_alias_matchers()


def _institutions_mentioned(text: str) -> set:
    normalized = _normalize_text(text)
    mentioned = set()
    for kind, matcher, key in _INSTITUTION_ALIAS_MATCHERS:
        if kind == "substring":
            if matcher in normalized:
                mentioned.add(key)
        elif matcher.search(normalized):
            mentioned.add(key)
    return mentioned


def _entry_is_verifiable(text: str, allowed_keys: set) -> bool:
    """条目里的机构指称必须全部可核实；泛指机构（投行/机构）同样不行。"""
    mentioned = _institutions_mentioned(text)
    if mentioned:
        return mentioned <= allowed_keys
    normalized = _normalize_text(text)
    return not any(term in normalized for term in GENERIC_INSTITUTION_TERMS)


def sanitize_institution_claims(
    result: Dict[str, Any],
    institution_predictions: Optional[List[Dict]],
) -> Dict[str, Any]:
    """机构数据缺失时清掉 LLM 输出里的机构判断；有数据时只保留可核实机构。

    - `institution_targets`：仅保留名称可匹配到「可核实机构」的条目；
      数据缺失时结果必然为空数组。
    - 列表字段（核心看涨逻辑 / 主要风险 / 市场共识）：删除提及不可核实机构
      或泛指机构的条目。宁可少一条要点，不展示无法核实的内容。
    """
    cleaned = dict(result) if isinstance(result, dict) else {}

    allowed_keys = set()
    for pred in usable_institution_predictions(institution_predictions):
        inst = match_institution(pred.get("name"))
        if inst is not None:
            allowed_keys.add(inst.key)

    for field in ("core_bullish_logic", "main_risks", "market_consensus"):
        items = cleaned.get(field)
        if isinstance(items, list):
            cleaned[field] = [
                item
                for item in items
                if _entry_is_verifiable(_text_of(item), allowed_keys)
            ]

    targets = cleaned.get("institution_targets")
    kept = []
    for target in targets if isinstance(targets, list) else []:
        claimed = target.get("institution") if isinstance(target, dict) else target
        inst = match_institution(claimed)
        if inst is not None and inst.key in allowed_keys:
            kept.append(target)
    cleaned["institution_targets"] = kept

    return cleaned


__all__ = [
    "GENERIC_INSTITUTION_TERMS",
    "has_analysis_content",
    "sanitize_institution_claims",
    "usable_institution_predictions",
]