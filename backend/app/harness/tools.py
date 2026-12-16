"""数据工具层：技能通过声明式工具 id 按需取数。

这是 harness 与业务数据之间的可替换边界 —— 技能声明自己依赖哪些工具
（写进代际清单），运行时把 ``ToolRegistry.call`` 绑到 ``HarnessContext`` 上，
技能在 ``prepare`` 里调 ``ctx.tool("news_window", hours=24)`` 即可拿到数据，
不再各自内联 SQL / 组装代码。新增一个数据来源 = 注册一条工具。
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Tuple

from app.harness.contracts import HarnessContext, ToolSpec

ToolFn = Callable[..., Any]


class ToolRegistry:
    """工具注册表：id → (声明, 实现)。调用缺失工具会明确报错，不静默返回空。"""

    def __init__(self) -> None:
        self._tools: Dict[str, Tuple[ToolSpec, ToolFn]] = {}

    def register(self, spec: ToolSpec, fn: ToolFn) -> None:
        if spec.id in self._tools:
            raise ValueError(f"重复注册工具：{spec.id}")
        self._tools[spec.id] = (spec, fn)

    def has(self, tool_id: str) -> bool:
        return tool_id in self._tools

    def call(self, tool_id: str, ctx: HarnessContext, **params: Any) -> Any:
        if tool_id not in self._tools:
            raise KeyError(f"未注册的数据工具：{tool_id}")
        _, fn = self._tools[tool_id]
        return fn(ctx, **params)

    def specs(self) -> List[ToolSpec]:
        return [spec for spec, _ in self._tools.values()]

    def ids(self) -> List[str]:
        return list(self._tools.keys())


# --------------------------------------------------------------------------- #
# 内置工具实现（全部延迟导入业务模块，避免包导入期形成环）
# --------------------------------------------------------------------------- #
def _news_window(ctx: HarnessContext, *, hours: int = 24, limit: int | None = None) -> Dict[str, Any]:
    """最近 N 小时的分析新闻：消息板块 + gold_news 去重合并，并附格式化文本。"""
    from app.services.analysis_input import load_analysis_news
    from app.services.news_service import format_news_for_prompt

    items = load_analysis_news(ctx.db, hours=hours, limit=limit)
    return {
        "items": items,
        "block": format_news_for_prompt(items) if items else "",
        "count": len(items),
    }


def _price_context(ctx: HarnessContext) -> Any:
    """当前金价上下文（最新收盘、日涨跌、窗口涨跌、as_of）；无数据返回 None。"""
    from app.services.analysis_input import build_price_context

    return build_price_context(ctx.db)


def _price_window(ctx: HarnessContext) -> Any:
    """滚动 12 个月的价格统计窗口（口径唯一实现在 price_window）；无数据返回 None。"""
    from app.services.price_window import compute_price_window

    return compute_price_window(ctx.db)


def _recent_prices(ctx: HarnessContext, *, days: int = 10) -> List[Any]:
    """最近 N 天的金价日线记录（按日期倒序）。"""
    from datetime import timedelta

    from app.models.gold_price import GoldPrice
    from app.utils import timeutil

    cutoff = timeutil.now_naive() - timedelta(days=days)
    if ctx.db is None:
        return []
    return (
        ctx.db.query(GoldPrice)
        .filter(GoldPrice.date >= cutoff)
        .order_by(GoldPrice.date.desc())
        .limit(days)
        .all()
    )


def build_builtin_tools() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            id="news_window",
            title="新闻窗口",
            description="读取最近 N 小时的分析新闻（消息板块高权威条目 + RSS，去重合并并格式化）。",
        ),
        _news_window,
    )
    registry.register(
        ToolSpec(
            id="price_context",
            title="金价上下文",
            description="读取当前金价、日涨跌与滚动窗口涨跌（没有行情时返回 None，不造数）。",
        ),
        _price_context,
    )
    registry.register(
        ToolSpec(
            id="price_window",
            title="价格窗口统计",
            description="读取滚动 12 个月的价格窗口统计（涨跌幅、高低点、振幅）。",
        ),
        _price_window,
    )
    registry.register(
        ToolSpec(
            id="recent_prices",
            title="近期日线价格",
            description="读取最近 N 天的金价日线记录，供投资建议等技能使用。",
        ),
        _recent_prices,
    )
    return registry