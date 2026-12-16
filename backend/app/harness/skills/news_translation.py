"""消息板块翻译技能：英文标题 / 摘要 → 中文标题 + 中文导语。

翻译的 prompt 与结果校验仍在 ``app.services.news_translation``（它们是
被单测直接覆盖的纯函数）；这里声明技能契约，把模型调用纳入 harness 账本，
由运行时负责预算 / 重试 / 次数统计（翻译不启用输入指纹门控：每批都是新条目）。
"""
from __future__ import annotations

from typing import Any, Dict

from app.harness.contracts import HarnessContext, ParseOutcome, PromptPlan, SkillSpec
from app.harness.skills.base import PromptSkill

SPEC = SkillSpec(
    id="news_translation",
    title="消息翻译",
    description="把一批待翻译的英文消息条目翻成中文标题与导语（只压缩原文事实，不许扩写）。",
    version="1.0.0",
    tools=(),
    cache_key="news_translation",
    temperature=0.2,
    uses_fingerprint_gate=False,
    requires_content=False,
)


class NewsTranslationSkill(PromptSkill):
    spec = SPEC
    digest_source = "news_translation:v1"

    def prepare(self, ctx: HarnessContext) -> PromptPlan:
        prompt = ctx.param("prompt", "")
        if not prompt:
            return PromptPlan(
                blocked=True,
                blocked_status="blocked:no_pending",
                blocked_payload={},
                blocked_reason="没有待翻译条目",
            )
        return PromptPlan(prompt=prompt, volatile=())

    def parse(self, response: Any, ctx: HarnessContext) -> ParseOutcome:
        # 延迟导入：news_translation 服务依赖 llm_provider，避免模块级循环
        from app.services.news_translation import parse_translation_payload

        content = getattr(response, "content", "") or ""
        allowed_ids = ctx.param("allowed_ids") or []
        parsed = parse_translation_payload(content, allowed_ids)
        return ParseOutcome(payload=parsed, parsed_ok=True, has_content=bool(parsed))

    def fallback(self, ctx: HarnessContext) -> Dict[str, Any]:
        return {}