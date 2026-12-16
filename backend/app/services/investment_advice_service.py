"""投资建议分析服务 - 优化版（支持快速缓存响应）"""
from typing import List, Dict, Any, Optional
from datetime import timedelta
from sqlalchemy.orm import Session
from concurrent.futures import ThreadPoolExecutor
import asyncio

from app.harness.contracts import HarnessContext
from app.harness.registry import get_runtime
from app.harness.skills.investment_advice import (
    InvestmentAdviceSkill,
    default_advice,
)
from app.services.news_service import NEWS_PROMPT_LIMIT, format_news_for_prompt
from app.services.analysis_input import CAPABILITY_NOTE, load_analysis_news
from app.utils import timeutil
from app.models.gold_price import GoldPrice
from app.config import settings
from app.services import llm_gate
from app.services import price_basis
from app.services.cache_manager import CacheManager, AI_ANALYSIS_CACHE_TTL
from app.services.single_flight import single_flight
from app.services.institution_prediction_service import usable_institution_predictions
from app.services.llm_provider import get_chat_llm
import json
import logging
from loguru import logger

logger = logging.getLogger(__name__)

# 全局线程池
_executor = ThreadPoolExecutor(max_workers=2)


# 输入指纹门控的键：必须与 Service._ANALYSIS_KEY 一致（守卫逐对断言）。
GATE_KEY = "investment_advice"


# 响应契约的归一 / 判据在 advice_contract（服务与技能共用的中立模块）；
# 这里原样再导出，旧的 `from app.services.investment_advice_service import ...` 仍然可用。
from app.services.advice_contract import (  # noqa: E402
    ADVICE_CONTRACT_DEFAULTS,
    advice_has_content,
    normalize_advice_result,
)


class InvestmentAdviceAnalyzer:
    """使用LangChain Agent分析市场数据，生成个性化投资建议"""

    def __init__(self):
        self._llm = None
        # 输入未变时跳过重算、直接复用 Service 写的同一份缓存（同 key、同 TTL）。
        self.cache = CacheManager(GATE_KEY, ttl=AI_ANALYSIS_CACHE_TTL)

    @property
    def llm(self):
        """延迟创建 LLM 实例（供应商由 llm_provider 工厂统一决定）"""
        if self._llm is None:
            self._llm = get_chat_llm(temperature=0.7)
        return self._llm

    def _fetch_recent_news(self, db: Session, hours: int = 24) -> List[Dict]:
        """最近 N 小时的统一分析新闻输入（消息板块 + gold_news，去重合并）。

        历史：原实现按 `created_at`（入库时刻）过滤与排序，窗口与顺序都不对；
        后来统一走 `NewsService.get_recent_news()`（按发布时刻）。2026-10-02
        起再进一步：与消息板块的高权威条目合并
        （`analysis_input.load_analysis_news`），央行 / 通讯社的消息首次进入
        这条链路。最多取 20 条，最终进 prompt 的条数由 NEWS_PROMPT_LIMIT 管。
        """
        return load_analysis_news(db, hours=hours, limit=20)

    def _fetch_recent_prices(self, db: Session, days: int = 10) -> List[GoldPrice]:
        """获取最近N天的价格数据"""
        cutoff_date = timeutil.now_naive() - timedelta(days=days)
        return db.query(GoldPrice).filter(
            GoldPrice.date >= cutoff_date
        ).order_by(GoldPrice.date.desc()).limit(days).all()

    def _fetch_window_data(self, db: Session):
        """按**滚动 12 个月**取价格统计（口径的唯一实现在 price_window）。

        原实现写死 ``datetime(2025, 1, 1)``：进入 2026 年后，所谓「年内涨幅」
        实际是最近 21 个月的涨幅，被当成事实写进 prompt。窗口现在锚定在数据里
        最新的一条价格上，跨年不失效；数据不足 12 个月时如实标注实际长度。
        没有行情数据时返回 None（不造数）。
        """
        from app.services.price_window import compute_price_window

        window = compute_price_window(db)
        if window is None:
            logger.warning("[InvestmentAdvice] 数据库里没有可用金价，prompt 中标注为暂无数据")
        return window

    @staticmethod
    def _format_window_block(window) -> str:
        """把窗口统计拼成 prompt 里的一段。涨跌幅与高低振幅分名，禁止混用。"""
        return (
            f"- 当前金价（最新收盘）: ${window.end_price:.2f} 美元/盎司\n"
            f"- {window.label}涨跌（首尾收盘比较，{window.window_start.isoformat()} 至 "
            f"{window.window_end.isoformat()}）: {window.change_pct:+.2f}%\n"
            f"- 期间最高: ${window.high:.2f}（{window.high_date.isoformat()}）\n"
            f"- 期间最低: ${window.low:.2f}（{window.low_date.isoformat()}）\n"
            f"- 高低振幅: {window.amplitude_pct:.2f}%（(最高−最低)/最低，非波动率、非年化）"
        )

    def _format_news(self, news_list: List[Dict]) -> str:
        """格式化新闻内容。

        统一走 `news_service.format_news_for_prompt` —— 这里原先自己拼一份，
        用的是 `created_at`（入库时刻）而不是 `published_at`（发布时刻）。
        """
        return format_news_for_prompt(news_list, limit=NEWS_PROMPT_LIMIT)

    def _format_prices(self, prices: List[GoldPrice]) -> str:
        """格式化价格数据"""
        if not prices:
            return "暂无价格数据"
        
        formatted = []
        for price in prices:
            formatted.append(f"- {price.date.strftime('%Y-%m-%d')}: ${price.close_price:.2f}")
        return "\n".join(formatted)

    def has_analyzable_inputs(
        self,
        db: Session,
        bullish_factors: List[Dict],
        bearish_factors: List[Dict],
        institution_predictions: List[Dict],
    ) -> bool:
        """是否存在任何值得分析的输入。

        四类输入（多空因子 / 可核实机构预测 / 近期新闻）全空时，LLM 没有任何
        依据可依 —— 调用它只会得到编造的策略与点位。此时整条链路直接降级。
        """
        if bullish_factors or bearish_factors:
            return True
        if usable_institution_predictions(institution_predictions):
            return True
        return bool(self._fetch_recent_news(db))

    def insufficient_data_advice(self, window) -> Dict[str, Any]:
        """降级结果：只给行情统计与「数据不足」说明，不给任何策略与点位。"""
        snapshot = None
        if window is not None:
            # 快照里的价格是窗口末的**日收盘**（`gold_prices`），口径与来源
            # 跟价格一起给：页面上「最新价」这一个数字必须能回答「这是哪天的」。
            snapshot = {
                "label": window.label,
                "window_start": window.window_start.isoformat(),
                "window_end": window.window_end.isoformat(),
                "latest_price": round(window.end_price, 2),
                "change_pct": round(window.change_pct, 2),
                "high": round(window.high, 2),
                "low": round(window.low, 2),
                "amplitude_pct": round(window.amplitude_pct, 2),
                "full_window": window.full_window,
                "as_of": window.window_end.isoformat(),
                "basis": price_basis.CLOSE,
                "basis_label": price_basis.label(price_basis.CLOSE),
                "source": "gold_prices 日线",
            }
        detail = (
            "当前没有可分析的数据输入（多空因子 / 可核实机构预测 / 近期新闻均为空），"
            "因此不生成任何策略与点位建议，也不调用模型。"
        )
        return {
            "analysis_status": "insufficient_data",
            "market_assessment": {},
            "strategies": [],
            "core_principles": [],
            "risk_warning": detail,
            "disclaimer": "行情统计不构成投资建议。",
            "price_snapshot": snapshot,
        }

    def analyze(
        self,
        db: Session,
        market_status: str,
        bullish_factors: List[Dict],
        bearish_factors: List[Dict],
        institution_predictions: List[Dict],
        *,
        force: bool = False,
    ) -> Dict[str, Any]:
        """分析市场数据并生成投资建议。

        取数仍由本类的 `_fetch_*` / `_format_*` 方法完成（测试与子类的接缝）；
        是否调用模型、输入指纹门控、模型调用、解析归一与运行账本全部交给
        ``app.harness.runtime``。`force=True`（用户显式刷新）跳过输入指纹门控。
        """
        try:
            recent_news = self._fetch_recent_news(db)
            window = self._fetch_window_data(db)
            recent_prices = self._fetch_recent_prices(db)

            price_block = (
                self._format_window_block(window)
            ) if window else "暂无行情数据（数据库里没有可用的金价记录）"

            news_content = self._format_news(recent_news)
            prices_content = self._format_prices(recent_prices)
            usable_institutions = usable_institution_predictions(institution_predictions)

            has_input = bool(
                bullish_factors
                or bearish_factors
                or usable_institutions
                or recent_news
            )
            if not has_input:
                logger.info("[InvestmentAdvice] 缺少可分析输入，跳过 LLM，返回数据不足说明")

            bullish_content = json.dumps(bullish_factors, ensure_ascii=False, indent=2) if bullish_factors else "暂无数据"
            bearish_content = json.dumps(bearish_factors, ensure_ascii=False, indent=2) if bearish_factors else "暂无数据"
            institution_content = json.dumps(usable_institutions, ensure_ascii=False, indent=2) if usable_institutions else "暂无数据"

            ctx = HarnessContext(
                skill_id=GATE_KEY,
                db=db,
                llm_factory=lambda: self.llm,
                cache=self.cache,
                params={
                    "has_input": has_input,
                    "insufficient_payload": (
                        None if has_input else self.insufficient_data_advice(window)
                    ),
                    "capability_note": CAPABILITY_NOTE,
                    "price_block": price_block,
                    "market_status": market_status,
                    "prices_content": prices_content,
                    "bullish_content": bullish_content,
                    "bearish_content": bearish_content,
                    "institution_content": institution_content,
                    "news_content": news_content,
                },
            )
            return get_runtime().execute(InvestmentAdviceSkill(), ctx, force=force)
        except Exception as e:
            logger.error(f"投资建议分析失败: {e}")
            return self.get_default_advice()

    def get_default_advice(self) -> Dict[str, Any]:
        """分析不可用时返回的结构 —— **内容为空**。

        这里以前返回三档写死的策略，还带着「等待金价回调至2700-2750美元区间」
        这类具体点位。编造投资点位比编造新闻更危险，直接删掉。
        """
        return default_advice()


class InvestmentAdviceService:
    """投资建议服务 - 优化版（支持快速缓存响应）"""

    def __init__(self, db: Session):
        self.db = db
        self.analyzer = InvestmentAdviceAnalyzer()
        self.cache = CacheManager("investment_advice", ttl=AI_ANALYSIS_CACHE_TTL)

    def _build_metadata(
        self, result: Dict[str, Any], *, cached: bool, cache_source: str
    ) -> Dict[str, Any]:
        """统一的 metadata 装配；降级结果如实标注 insufficient_data。

        否则前端只能看到空数组，会把「数据不足」错报成「暂不可用」。
        """
        if result.get("analysis_status") == "insufficient_data":
            return {
                "cached": cached,
                "status": "insufficient_data",
                "cache_source": "insufficient_data",
                "message": result.get("risk_warning") or "",
                "generated_at": timeutil.now_iso(),
                "data_sources": ["行情统计"],
                "analysis_method": "确定性降级（未调用 LLM）",
            }
        return {
            "cached": cached,
            "cache_source": cache_source,
            "generated_at": timeutil.now_iso(),
            "data_sources": ["实时金价数据", "市场因子分析", "机构预测", "24小时新闻"],
            "analysis_method": "LLM 实时分析" if cache_source == "llm_realtime" else "LLM 综合分析",
        }

    def get_investment_advice(
        self,
        market_status: str = "",
        bullish_factors: List[Dict] = None,
        bearish_factors: List[Dict] = None,
        institution_predictions: List[Dict] = None,
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """
        获取投资建议 - 快速响应版本（<50ms）

        优化策略：
        1. 优先从文件缓存读取（<10ms）
        2. 无缓存时返回默认数据并触发后台分析
        3. use_cache=False时直接执行实时 LLM 分析

        Args:
            market_status: 市场状态
            bullish_factors: 看涨因子
            bearish_factors: 看跌因子
            institution_predictions: 机构预测
            use_cache: 是否使用缓存（默认True，立即返回缓存数据）

        Returns:
            投资建议分析结果
        """
        # 降级语义：四类输入全空时不调 LLM、不读旧缓存 —— 没有任何依据时，
        # 模型能给出的只有编造；此时只返回行情统计 +「数据不足」说明。
        if not self.analyzer.has_analyzable_inputs(
            self.db,
            bullish_factors or [],
            bearish_factors or [],
            institution_predictions or [],
        ):
            logger.info("[InvestmentAdvice] 缺少可分析输入，跳过 LLM，返回数据不足说明")
            degraded = self.analyzer.insufficient_data_advice(
                self.analyzer._fetch_window_data(self.db)
            )
            degraded["metadata"] = self._build_metadata(
                degraded, cached=False, cache_source="insufficient_data"
            )
            return degraded

        # 如果强制刷新，直接执行实时 LLM 分析
        if not use_cache:
            logger.info("[InvestmentAdvice] 强制刷新，执行实时 LLM 分析...")
            try:
                result = normalize_advice_result(
                    self.analyzer.analyze(
                        self.db,
                        market_status,
                        bullish_factors or [],
                        bearish_factors or [],
                        institution_predictions or [],
                        force=True,
                    )
                )
                self.cache.set(result)
                result["metadata"] = self._build_metadata(
                    result, cached=False, cache_source="llm_realtime"
                )
                return result
            except Exception as e:
                logger.error(f"[InvestmentAdvice] 实时分析失败: {e}")
                # 如果分析失败，返回缓存数据
                pass
        
        # 1. 首先尝试文件缓存（最快，支持多进程共享）
        cached_data = self.cache.get()
        if cached_data:
            # 老缓存可能缺契约键（见 normalize_advice_result 的注释）——
            # 读出口再兜一层，缺键不许把整个接口带崩。
            cached_data = normalize_advice_result(cached_data)
            cached_data["metadata"] = self._build_metadata(
                cached_data, cached=True, cache_source="file"
            )
            return cached_data

        # 2. 无缓存时，返回默认数据并触发后台更新
        #
        # 这里必须用 analyzer.get_default_advice()：它的结构与 analyze() 一致
        # （market_assessment / strategies / core_principles / risk_warning / disclaimer）。
        # 原实现调用的是 _get_default_response() —— 一份结构完全不同的历史遗留
        # （strategy / allocation / actions / expected_return），
        # 导致缓存未命中时接口返回的内容里有 4 个前端依赖的字段是 undefined：
        # 页面显示内置兜底策略、市场评估一片空白、免责声明消失。
        default_data = self.analyzer.get_default_advice()
        # analyzer 的默认值不带 metadata，这里补上 ——
        # 前端靠它判断「这是占位内容还是本次分析结果」。
        default_data["metadata"] = {
            "cached": False,
            "status": "analyzing",
            "message": "AI分析进行中，首次加载可能需要1-2分钟",
            "data_sources": ["实时金价数据", "市场因子分析", "机构预测", "24小时新闻"],
            "analysis_method": "LLM 综合分析",
        }
        
        # 触发后台分析
        self._trigger_background_analysis(
            market_status,
            bullish_factors or [],
            bearish_factors or [],
            institution_predictions or []
        )
        
        return default_data

    _ANALYSIS_KEY = "investment_advice"

    def _trigger_background_analysis(
        self,
        market_status: str,
        bullish_factors: List[Dict],
        bearish_factors: List[Dict],
        institution_predictions: List[Dict],
        force: bool = False
    ) -> None:
        """触发后台分析（不阻塞，同一服务同时只跑一个）。"""
        if not single_flight.try_begin(self._ANALYSIS_KEY):
            return
        try:
            _executor.submit(
                self._guarded_background_task,
                market_status,
                bullish_factors,
                bearish_factors,
                institution_predictions,
                force
            )
        except Exception as e:
            single_flight.end(self._ANALYSIS_KEY)
            logger.error(f"[InvestmentAdvice] 触发后台分析失败: {e}")

    def _guarded_background_task(self, *args) -> None:
        """执行后台任务，结束后释放单飞占位。"""
        try:
            self._background_analysis_task(*args)
        finally:
            single_flight.end(self._ANALYSIS_KEY)


    def _background_analysis_task(
        self,
        market_status: str,
        bullish_factors: List[Dict],
        bearish_factors: List[Dict],
        institution_predictions: List[Dict],
        force: bool = False
    ) -> None:
        """后台分析任务"""
        try:
            from app.database import SessionLocal
            db = SessionLocal()
            try:
                result = self.analyzer.analyze(
                    db,
                    market_status,
                    bullish_factors,
                    bearish_factors,
                    institution_predictions,
                    force=force,
                )
                # 更新文件缓存
                self.cache.set(result)
                logger.info(f"[InvestmentAdvice] 后台分析完成，时间: {timeutil.now()}")
            finally:
                db.close()
        except Exception as e:
            logger.error(f"[InvestmentAdvice] 后台分析失败: {e}")

    def refresh_analysis_sync(
        self,
        market_status: str = "",
        bullish_factors: List[Dict] = None,
        bearish_factors: List[Dict] = None,
        institution_predictions: List[Dict] = None,
        *,
        force: bool = False
    ) -> Dict[str, Any]:
        """同步刷新分析（阻塞，仅用于定时任务）。

        若同服务已有分析在跑（例如启动预热触发的后台任务），直接跳过 ——
        它产出的就是同一份结果，重复执行只是多花一次 LLM 费用。
        默认受输入指纹门控：输入没变就不重算（force=True 可绕过）。
        """
        if not single_flight.try_begin(self._ANALYSIS_KEY):
            logger.warning("[InvestmentAdvice] 已有分析在执行，跳过本次刷新")
            return self.cache.get() or {}
        try:
            result = self.analyzer.analyze(
                self.db,
                market_status,
                bullish_factors or [],
                bearish_factors or [],
                institution_predictions or [],
                force=force,
            )
            self.cache.set(result)
            return result
        finally:
            single_flight.end(self._ANALYSIS_KEY)

    async def refresh_analysis_async(
        self,
        market_status: str = "",
        bullish_factors: List[Dict] = None,
        bearish_factors: List[Dict] = None,
        institution_predictions: List[Dict] = None,
        *,
        force: bool = True
    ) -> Dict[str, Any]:
        """异步刷新分析 —— 用户显式刷新（POST /refresh），默认不受指纹门控限制。"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            _executor,
            partial(self.refresh_analysis_sync, force=force),
            market_status,
            bullish_factors,
            bearish_factors,
            institution_predictions
        )
