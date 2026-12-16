"""黄金市场综合分析服务 - 使用 LLM 进行全方位市场总结"""
from typing import List, Dict, Any, Optional

from sqlalchemy.orm import Session
from concurrent.futures import ThreadPoolExecutor
import asyncio
import json
import logging
import re

from app.harness.contracts import HarnessContext
from app.harness.parsing import extract_json_object
from app.harness.registry import get_runtime
from app.harness.skills.market_summary import (
    MarketSummarySkill,
    build_analysis_prompt,
    default_analysis,
)
from app.services.analysis_input import CAPABILITY_NOTE
from app.services.news_service import NEWS_PROMPT_LIMIT, format_news_for_prompt
from app.utils import timeutil
from app.config import settings
from app.services import llm_gate
from app.services import price_basis
from app.services.cache_manager import CacheManager, AI_ANALYSIS_CACHE_TTL
from app.services.single_flight import single_flight
from app.services.claim_guard import (
    GENERIC_INSTITUTION_TERMS,
    has_analysis_content,
    sanitize_institution_claims,
    usable_institution_predictions,
)
from app.services.llm_provider import get_chat_llm
from loguru import logger

logger = logging.getLogger(__name__)

# 机构数据的诚实性守卫（has_analysis_content / sanitize_institution_claims /
# usable_institution_predictions）已拆到 app/services/claim_guard.py ——
# 市场总结技能与这里共用同一份实现，上方已导入并保留同名再导出。

# 全局线程池
_executor = ThreadPoolExecutor(max_workers=2)

# 输入指纹门控的键：必须与 Service._ANALYSIS_KEY 一致（守卫逐对断言）。
GATE_KEY = "market_summary"


class MarketSummaryAnalyzer:
    """使用 LLM 分析所有市场数据，生成综合市场总结"""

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

    def analyze(
        self,
        db: Session,
        market_status: str,
        bullish_factors: List[Dict],
        bearish_factors: List[Dict],
        institution_predictions: List[Dict],
        recent_news: List[Dict] = None,
        *,
        force: bool = False,
    ) -> Dict[str, Any]:
        """分析所有市场数据，生成综合总结。`force=True` 跳过输入指纹门控。

        输入由调用方传入；prompt 装配、输入指纹门控、模型调用、解析、
        机构数据诚实性清洗与运行账本全部由 ``app.harness.runtime`` 负责。
        """
        ctx = HarnessContext(
            skill_id=GATE_KEY,
            db=db,
            llm_factory=lambda: self.llm,
            cache=self.cache,
            params={
                "market_status": market_status,
                "bullish_factors": bullish_factors or [],
                "bearish_factors": bearish_factors or [],
                "institution_predictions": institution_predictions or [],
                "recent_news": recent_news or [],
            },
        )
        return get_runtime().execute(MarketSummarySkill(), ctx, force=force)

    def _build_analysis_prompt(
        self,
        market_status: str,
        bullish_factors: List[Dict],
        bearish_factors: List[Dict],
        institution_predictions: List[Dict],
        recent_news: List[Dict] = None
    ) -> str:
        """构建分析提示词（唯一实现在 app.harness.skills.market_summary）。"""
        return build_analysis_prompt(
            market_status,
            bullish_factors,
            bearish_factors,
            institution_predictions,
            recent_news,
        )

    def _parse_analysis_result(
        self, analysis_text: str, response: Any = None
    ) -> Dict[str, Any]:
        """解析 LLM 返回的分析结果（统一 JSON 提取器；失败落空结构）。"""
        data = extract_json_object(analysis_text)
        if data is None:
            logger.error("JSON解析错误（分析输出里没有可用的 JSON 对象）")
            return self._get_default_analysis()
        return data

    def _get_default_analysis(self) -> Dict[str, Any]:
        """分析不可用时返回的结构 —— **内容为空**。

        这里以前返回写死的机构目标价（高盛 5400 / 瑞银 5000 / 摩根士丹利 4500）、
        一个凭空的 current_price=5067，以及一整段综合判断文案。
        """
        return default_analysis()

class MarketSummaryService:
    """市场综合分析服务 - 支持缓存优化"""

    def __init__(self, db: Session):
        self.db = db
        self.analyzer = MarketSummaryAnalyzer()
        self.cache = CacheManager("market_summary", ttl=AI_ANALYSIS_CACHE_TTL)

    def _realtime_price_meta(self) -> Optional[Dict[str, Any]]:
        """实时金价 + 它自己的时间 / 口径 / 来源 —— 四者同源同刻。

        为什么必须一起取（而不是各取各的）：金价在页面上出现在五处，
        只给数字不给时间，读者无法判断「$4,170 是刚才的，还是昨天的收盘」。
        时间取**这个价格自己的** as-of 字段，不拿当前时间顶替。

        取不到金价时整个返回 None —— 不编价格，也不编时间。
        """
        try:
            from app.services.gold_service import GoldService

            stats = GoldService(self.db).get_statistics()
        except Exception as e:
            logger.error(f"[MarketSummary] 获取实时价格失败: {e}")
            return None
        if not stats:
            return None
        # 不要在这里兜一个写死的数字：取不到就该是 None，
        # 否则 5067 会被当成真实金价写进 prompt 与响应。
        price = stats.get("current_price")
        if price is None:
            return None
        # 口径与 /api/gold/stats 同一套判定（实时源全挂时退回日收盘）。
        basis = price_basis.REALTIME if stats.get("is_realtime") else price_basis.CLOSE
        return {
            "price": price,
            "as_of": stats.get("price_as_of") or stats.get("updated_at"),
            "basis": basis,
            "basis_label": price_basis.label(basis),
            "source": stats.get("data_source"),
        }

    @staticmethod
    def _apply_price_meta(target: Dict[str, Any], meta: Optional[Dict[str, Any]]) -> None:
        """把金价与它的时间 / 口径 / 来源一起写进响应（三个分支共用一处口径）。"""
        meta = meta or {}
        target["current_price"] = meta.get("price")
        target["price_as_of"] = meta.get("as_of")
        target["price_basis"] = meta.get("basis")
        target["price_basis_label"] = meta.get("basis_label")
        target["price_source"] = meta.get("source")

    def get_market_summary(
        self,
        market_status: str = "",
        bullish_factors: List[Dict] = None,
        bearish_factors: List[Dict] = None,
        institution_predictions: List[Dict] = None,
        recent_news: List[Dict] = None,
        use_cache: bool = True,
        force: bool = True
    ) -> Dict[str, Any]:
        """
        获取市场综合分析 - 快速响应版本（<50ms）

        Args:
            market_status: 市场状态
            bullish_factors: 看涨因子
            bearish_factors: 看跌因子
            institution_predictions: 机构预测
            recent_news: 最近新闻
            use_cache: 是否使用缓存

        Returns:
            市场综合分析结果
        """
        # 获取实时金价（用于覆盖结果中的价格）—— 价格与它的时间 / 口径 / 来源
        # 一次取全：三处响应分支都靠 `_apply_price_meta` 写同一组字段。
        price_meta = self._realtime_price_meta()

        # 不走缓存时执行实时 LLM 分析；`force` 决定是否无视输入指纹门控。
        # 启动引导必须传 force=False：重启时输入没变就不该再花一次调用
        # （2026-10-03 冷启动验收实测到该路径把每次重启都变成一次重复计费）。
        if not use_cache:
            logger.info("[MarketSummary] 跳过缓存，执行 LLM 分析（force=%s）...", force)
            try:
                result = self.analyzer.analyze(
                    self.db,
                    market_status,
                    bullish_factors or [],
                    bearish_factors or [],
                    institution_predictions or [],
                    recent_news or [],
                    force=force,
                )
                # 用实时价格覆盖AI生成的价格（连它的时间 / 口径 / 来源一起写）
                self._apply_price_meta(result, price_meta)
                self.cache.set(result)
                result["metadata"] = {
                    "cached": False,
                    "cache_source": "llm_realtime",
                    "generated_at": timeutil.now_iso(),
                    "data_sources": ["实时金价数据", "看涨因子", "看跌因子", "机构预测", "24小时新闻"],
                    "analysis_method": "LLM 综合分析"
                }
                return result
            except Exception as e:
                logger.error(f"[MarketSummary] 实时分析失败: {e}")
                pass

        # 1. 首先尝试文件缓存
        cached_data = self.cache.get()
        if cached_data:
            # 缓存可能是在机构数据不可用时生成的；按当前输入重新清洗，不能把
            # 「四大投行集体中性」这类无法核实的判断继续对外展示。
            cached_data = sanitize_institution_claims(cached_data, institution_predictions)
            # 用实时价格覆盖缓存中的价格（同样要覆盖时间 / 口径 / 来源：
            # 缓存里的价格与它的时间可能来自上一轮，不能只换数字留下旧时间）
            self._apply_price_meta(cached_data, price_meta)
            cached_data["metadata"] = {
                "cached": True,
                "cache_source": "file",
                "generated_at": timeutil.now_iso(),
                "data_sources": ["实时金价数据", "看涨因子", "看跌因子", "机构预测", "24小时新闻"],
                "analysis_method": "LLM 综合分析"
            }
            return cached_data

        # 2. 无缓存时，返回空内容 + 状态并触发后台分析。
        #
        # 这里以前返回一份写死的综合判断（还带着机构目标价与 current_price=5067），
        # 而那份内容与 MarketSummaryAnalyzer._get_default_analysis() 是**同一批
        # 数据的两份拷贝** —— 改一处忘一处就会不一致。现在只有一处定义，且为空。
        default_data = self.analyzer._get_default_analysis()
        default_data["metadata"] = {
            "cached": False,
            "status": "analyzing",
            "message": "AI分析进行中，首次加载可能需要1-2分钟",
        }
        # 实时价是真实取到的，可以填进去（取不到时四个字段一起为 None）
        self._apply_price_meta(default_data, price_meta)

        # 触发后台分析
        self._trigger_background_analysis(
            market_status,
            bullish_factors or [],
            bearish_factors or [],
            institution_predictions or [],
            recent_news or []
        )

        return default_data

    _ANALYSIS_KEY = "market_summary"

    def _trigger_background_analysis(
        self,
        market_status: str,
        bullish_factors: List[Dict],
        bearish_factors: List[Dict],
        institution_predictions: List[Dict],
        recent_news: List[Dict],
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
                recent_news,
                force
            )
        except Exception as e:
            single_flight.end(self._ANALYSIS_KEY)
            logger.error(f"[MarketSummary] 触发后台分析失败: {e}")

    def _guarded_background_task(
        self,
        market_status: str,
        bullish_factors: List[Dict],
        bearish_factors: List[Dict],
        institution_predictions: List[Dict],
        recent_news: List[Dict],
        force: bool = False,
    ) -> None:
        """执行后台分析，结束后释放单飞占位。

        这里必须新建数据库会话：原实现直接用 self.db（请求级会话），
        而本方法运行在另一个线程里，请求结束时那个会话可能已经关闭。
        """
        from app.database import SessionLocal

        db = SessionLocal()
        try:
            logger.info("[MarketSummary] 后台分析启动...")
            result = self.analyzer.analyze(
                db,
                market_status,
                bullish_factors,
                bearish_factors,
                institution_predictions,
                recent_news,
                force=force,
            )
            self.cache.set(result)
            logger.info("[MarketSummary] 后台分析完成，结果已缓存")
        except Exception as e:
            logger.error(f"[MarketSummary] 后台分析失败: {e}")
        finally:
            db.close()
            single_flight.end(self._ANALYSIS_KEY)
