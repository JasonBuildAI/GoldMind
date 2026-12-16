"""看涨因子分析服务 - 优化版（联网搜索可选，默认走数据库 / RSS）"""
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_
from concurrent.futures import ThreadPoolExecutor
import asyncio
from functools import partial

from app.harness.contracts import HarnessContext
from app.harness.registry import get_runtime
from app.harness.skills._templates import BULLISH_PROMPT_TEMPLATE
from app.harness.skills.bullish_factors import BullishFactorsSkill, default_factors
from app.services.analysis_input import build_analysis_input, load_analysis_news
from app.services.factor_validation import validate_factor_response
from app.services.news_service import format_news_for_prompt
from app.utils import timeutil
from app.models.analysis import MarketFactor, FactorType, ImpactLevel
from app.config import settings
from app.services.ai_payload import with_last_updated
from app.services.cache_manager import CacheManager, AI_ANALYSIS_CACHE_TTL
from app.services import llm_gate
from app.services.single_flight import single_flight
from app.services.llm_provider import get_chat_llm
from app.services.web_search_service import get_web_search_service
import json
from loguru import logger

# 全局线程池（所有服务共享）
_executor = ThreadPoolExecutor(max_workers=4)


# 输入指纹门控的键：必须与 Service._ANALYSIS_KEY 一致（守卫逐对断言）。
GATE_KEY = "bullish_factors"


class BullishFactorAnalyzer:
    """使用联网搜索分析黄金市场看涨因子（不可用时回退数据库 / RSS）"""
    
    def __init__(self):
        self._llm = None
        self.web_search_service = get_web_search_service()
        # 输入未变时跳过重算、直接复用 Service 写的同一份缓存（同 key、同 TTL）。
        self.cache = CacheManager(GATE_KEY, ttl=AI_ANALYSIS_CACHE_TTL)
        # 提示词模板的唯一真源在 app.harness.skills._templates（这里保留属性名兼容旧引用）
        self.prompt_template = BULLISH_PROMPT_TEMPLATE

    @property
    def llm(self):
        """延迟创建 LLM 实例（供应商由 llm_provider 工厂统一决定）"""
        if self._llm is None:
            self._llm = get_chat_llm(temperature=0.7)
        return self._llm

    def fetch_recent_news(self, db: Session, hours: int = 24) -> List[Dict[str, Any]]:
        """最近 N 小时的分析新闻输入（消息板块高权威条目 + gold_news，去重合并）。"""
        return load_analysis_news(db, hours=hours)
    
    def fetch_news_from_web(self) -> List[Dict[str, Any]]:
        """从网络获取最新新闻（当数据库为空时使用）"""
        import feedparser
        
        all_news = []
        
        # RSS源列表
        rss_sources = [
            ('https://finance.sina.com.cn/money/gold/gold_xh.shtml', '新浪财经'),
            ('https://www.fx168.com/gold/', 'FX168'),
            ('https://www.jin10.com/', '金十数据'),
        ]
        
        for url, source in rss_sources:
            try:
                # 尝试RSS
                feed = feedparser.parse(url)
                for entry in feed.entries[:5]:
                    all_news.append({
                        'title': entry.get('title', ''),
                        'summary': entry.get('summary', '')[:200],
                        'source': source,
                        'published_at': timeutil.now_naive()
                    })
            except Exception as e:
                logger.error(f"获取 {source} 新闻失败: {e}")
        
        return all_news
    
    def analyze(self, db: Session, *, force: bool = False) -> Dict[str, Any]:
        """执行分析 - 尝试联网搜索，不可用时回退数据库 / RSS。

        `force=True`（用户显式刷新）跳过输入指纹门控。
        """
        # 联网搜索获取最新看涨因素（默认关闭，见 LLM_SEARCH_ENABLED）
        try:
            logger.info("[BullishFactor] 尝试联网搜索看涨因素...")
            search_result = self._search_bullish_factors()
            
            # 检查搜索结果是否有效
            search_result, dropped = validate_factor_response(search_result, side="bullish")
            if dropped:
                logger.warning(f"[BullishFactor] 搜索输出校验丢弃 {len(dropped)} 条: {dropped}")

            if search_result.get("bullish_factors") and len(search_result["bullish_factors"]) > 0:
                logger.info(f"[BullishFactor] 成功获取 {len(search_result['bullish_factors'])} 个看涨因素")
                search_result["last_updated"] = timeutil.now_str()
                search_result["data_source"] = "联网搜索"
                return search_result
            else:
                logger.warning("[BullishFactor] 搜索结果为空，使用备用方案")
                
        except Exception as e:
            logger.error(f"[BullishFactor] 联网搜索失败: {e}")
        
        # 备用方案：使用传统方式分析
        return self._analyze_with_traditional_llm(db, force=force)
    
    def _search_bullish_factors(self) -> Dict[str, Any]:
        """使用联网搜索查找看涨因素"""
        prompt = """请搜索并分析当前黄金市场的看涨因素。

请搜索最新的黄金市场新闻和分析报告，识别出5个最重要的看涨因子：

1. 美联储政策相关（降息预期、货币政策等）
2. 全球央行购金动态（各国央行增持黄金情况）
3. 美元信用/美债问题（美元走势、债务规模等）
4. 地缘政治风险（地区冲突、贸易摩擦等）
5. 供需基本面（矿产供应、投资需求等）

请严格按照以下JSON格式返回：

{
    "bullish_factors": [
        {
            "id": "fed-policy",
            "title": "美联储降息周期预期强化",
            "subtitle": "市场押注宽松周期开启，实际利率下行",
            "description": "详细描述该因素如何支撑金价上涨，基于最新新闻...",
            "details": [
                "具体要点1：基于最新数据",
                "具体要点2：基于最新数据", 
                "具体要点3：基于最新数据",
                "具体要点4：基于最新数据"
            ],
            "impact": "high"
        }
    ],
    "analysis_summary": "基于实时搜索的综合分析总结...",
    "search_time": "2026-02-01"
}

注意事项：
1. 必须返回有效的JSON格式
2. 每个因子的id必须是：fed-policy, central-bank, dollar-credit, geopolitical, supply-demand
3. impact只能是：high, medium, low
4. description和details必须基于搜索到的最新新闻内容
5. 确保5个因子都有数据
"""
        
        result = self.web_search_service.search_json(prompt)
        if not result.get("available"):
            # 联网搜索不可用（密钥缺失 / 插件未开通 / 凭证无权调用）时返回空结果，
            # 交给 analyze() 回退到数据库与 RSS 新闻。绝不编造因子 ——
            # 迁移前这里会把「搜索失败: ...」当成分析结果返回给上层。
            return {
                "bullish_factors": [],
                "analysis_summary": f"联网搜索不可用: {result.get('reason')}",
            }
        return result
    
    def _analyze_with_traditional_llm(
        self, db: Session, *, force: bool = False
    ) -> Dict[str, Any]:
        """传统 LLM 分析路径：交给 harness 运行时统一执行。

        新闻窗口 / 价格上下文由技能通过工具层读取；联网 RSS 兜底、输入指纹
        门控、模型调用、统一 JSON 解析、结构校验与运行账本全部由
        ``app.harness.runtime`` 负责（本类只保留取数接缝、缓存与落库）。
        """
        ctx = HarnessContext(
            skill_id=GATE_KEY,
            db=db,
            llm_factory=lambda: self.llm,
            cache=self.cache,
            params={"web_news_fetcher": self.fetch_news_from_web},
        )
        return get_runtime().execute(BullishFactorsSkill(), ctx, force=force)

    def _get_default_factors(self) -> Dict[str, Any]:
        """LLM 不可用 / 输出无法解析时返回的结构 —— **内容为空**。

        这里以前返回一组写死的看涨因子（「美联储降息周期」「美联储升息预期」…），
        每条都带具体描述与 impact。第 2 轮清掉的是**Service 类**里那份
        `_get_default_response()`，**Analyzer 类里这份漏掉了** —— 而它才是
        LLM 调用失败、JSON 解析失败、返回空内容这三条路径的落点。

        也就是说：模型一旦出问题，页面照样会显示一份看起来完整的分析，
        用户完全无从分辨。那违反红线第 1 条
        （「不为了好看而展示编造的数据 —— 宁可显示「数据不可用」」）。

        现在返回空列表 + 状态，由前端显示「正在分析中」或「暂不可用」。
        """
        return default_factors()
    
    def save_to_database(self, db: Session, analysis_result: Dict[str, Any]) -> None:
        """将分析结果保存到数据库"""
        factors = analysis_result.get("bullish_factors", [])

        for factor_data in factors:
            # 检查是否已存在相同id的因子
            existing = db.query(MarketFactor).filter(
                and_(
                    MarketFactor.type == FactorType.BULLISH,
                    MarketFactor.title == factor_data["title"]
                )
            ).first()

            if existing:
                # 更新现有记录
                existing.subtitle = factor_data.get("subtitle", "")
                existing.description = factor_data.get("description", "")
                existing.details = factor_data.get("details", [])
                existing.impact = ImpactLevel(factor_data.get("impact", "medium"))
                existing.updated_at = timeutil.now_naive()
            else:
                # 创建新记录
                new_factor = MarketFactor(
                    type=FactorType.BULLISH,
                    title=factor_data["title"],
                    subtitle=factor_data.get("subtitle", ""),
                    description=factor_data.get("description", ""),
                    details=factor_data.get("details", []),
                    impact=ImpactLevel(factor_data.get("impact", "medium"))
                )
                db.add(new_factor)
        
        db.commit()


class BullishFactorService:
    """看涨因子服务类 - 优化版"""
    
    def __init__(self, db: Session):
        self.db = db
        self.analyzer = BullishFactorAnalyzer()
        self.cache = CacheManager("bullish_factors", ttl=AI_ANALYSIS_CACHE_TTL)
    
    @with_last_updated
    def get_bullish_factors(self, use_cache: bool = True) -> Dict[str, Any]:
        """
        获取看涨因子 - 快速响应版本（<50ms）
        
        优化策略：
        1. 优先从缓存读取（<10ms）
        2. 无缓存时直接返回默认数据（<10ms）
        3. 后台触发AI分析
        4. use_cache=False时直接执行实时搜索
        
        Args:
            use_cache: 是否使用缓存（默认True，立即返回缓存数据）

        Returns:
            看涨因子分析结果
        """
        # 如果强制刷新，直接执行实时搜索
        if not use_cache:
            logger.info("[BullishFactor] 强制刷新，执行实时搜索...")
            try:
                result = self.analyzer.analyze(self.db, force=True)
                self.analyzer.save_to_database(self.db, result)
                self.cache.set(result)
                result["metadata"] = {
                    "cached": False,
                    "cache_source": "realtime_search",
                    "generated_at": timeutil.now_iso(),
                    "message": "基于联网搜索的最新数据"
                }
                return result
            except Exception as e:
                logger.error(f"[BullishFactor] 实时搜索失败: {e}")
                # 如果实时搜索失败，返回缓存数据
                pass
        
        # 1. 首先尝试缓存（支持多进程共享）
        cached_data = self.cache.get()
        if cached_data:
            cached_data, dropped = validate_factor_response(cached_data, side="bullish")
            if dropped:
                logger.warning(f"[BullishFactor] 缓存校验丢弃 {len(dropped)} 条: {dropped}")
            cached_data["metadata"] = {
                "cached": True,
                "cache_source": "file",
                "generated_at": timeutil.now_iso()
            }
            return cached_data
        
        # 2. 无缓存时，直接返回默认数据并触发后台更新
        default_data = self._get_default_response()
        
        # 触发后台分析
        self._trigger_background_analysis()
        
        return default_data
    
    def _get_default_response(self) -> Dict[str, Any]:
        """无缓存时立刻返回的响应 —— **内容为空**。

        这里以前返回一组写死的看涨因子，让页面在分析跑完前看起来「有内容」。
        那违反项目红线：「不为了好看而展示编造的数据 —— 宁可显示「数据不可用」」。
        编造的因子与真实分析在结构上完全一样，用户无从分辨。

        现在只回一个状态：前端据此显示「正在分析中」，而不是把内置文案当结论。
        """
        return {
            "bullish_factors": [],
            "analysis_summary": "",
            "last_updated": timeutil.now_str(),
            "metadata": {
                "cached": False,
                "status": "analyzing",
                "message": "AI分析进行中，首次加载可能需要1-2分钟",
            },
        }
    
    # 单飞去重用的键：同一服务同时只允许一个后台分析在跑
    _ANALYSIS_KEY = "bullish_factors"

    def _trigger_background_analysis(self, *, force: bool = False) -> None:
        """触发后台分析（不阻塞，同一服务同时只跑一个）。

        原实现每次触发都往线程池塞一个任务：N 个并发请求会把同一次分析重复执行
        N 遍，每一遍都真实调用付费 LLM。
        """
        if not single_flight.try_begin(self._ANALYSIS_KEY):
            return
        try:
            _executor.submit(self._guarded_background_task, force)
        except Exception as e:
            single_flight.end(self._ANALYSIS_KEY)
            logger.error(f"[BullishFactor] 触发后台分析失败: {e}")

    def _guarded_background_task(self, force: bool = False) -> None:
        """执行后台任务，结束后释放单飞占位。"""
        try:
            self._background_analysis_task(force=force)
        finally:
            single_flight.end(self._ANALYSIS_KEY)


    def _background_analysis_task(self, *, force: bool = False) -> None:
        """后台分析任务"""
        try:
            # 创建新的数据库会话
            from app.database import SessionLocal
            db = SessionLocal()
            try:
                result = self.analyzer.analyze(db, force=force)
                self.analyzer.save_to_database(db, result)
                # 更新缓存
                self.cache.set(result)
                logger.info(f"[BullishFactor] 后台分析完成，时间: {timeutil.now()}")
            finally:
                db.close()
        except Exception as e:
            logger.error(f"[BullishFactor] 后台分析失败: {e}")

    async def refresh_analysis_async(self, *, force: bool = True) -> Dict[str, Any]:
        """异步刷新分析 —— 用户显式刷新（POST /refresh），默认不受指纹门控限制。"""
        loop = asyncio.get_event_loop()

        # 在线程池中执行分析
        result = await loop.run_in_executor(
            _executor,
            partial(self._analyze_with_new_db, force=force)
        )

        return result

    def _analyze_with_new_db(self, *, force: bool = True) -> Dict[str, Any]:
        """使用新数据库会话执行分析"""
        from app.database import SessionLocal
        db = SessionLocal()
        try:
            result = self.analyzer.analyze(db, force=force)
            self.analyzer.save_to_database(db, result)
            self.cache.set(result)
            return result
        finally:
            db.close()

    def refresh_analysis_sync(self, *, force: bool = False) -> Dict[str, Any]:
        """同步刷新分析（阻塞，仅用于定时任务）。

        若同服务已有分析在跑（例如启动预热触发的后台任务），直接跳过 ——
        它产出的就是同一份结果，重复执行只是多花一次 LLM 费用。
        默认受输入指纹门控：输入没变就不重算（force=True 可绕过）。
        """
        if not single_flight.try_begin(self._ANALYSIS_KEY):
            logger.warning("[BullishFactor] 已有分析在执行，跳过本次刷新")
            return self.cache.get() or {}
        try:
            result = self.analyzer.analyze(self.db, force=force)
            self.analyzer.save_to_database(self.db, result)
            self.cache.set(result)
            return result
        finally:
            single_flight.end(self._ANALYSIS_KEY)
    
    def _get_factor_id(self, title: str) -> str:
        """根据标题获取因子ID"""
        id_map = {
            "美联储": "fed-policy",
            "央行": "central-bank",
            "美元": "dollar-credit",
            "地缘": "geopolitical",
            "供需": "supply-demand",
            "供应": "supply-demand"
        }
        
        for key, value in id_map.items():
            if key in title:
                return value
        
        return "other"
