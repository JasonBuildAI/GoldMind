"""Harness 运行时：所有分析技能的唯一执行路径。

一次运行（``execute``）的固定流程 —— 这部分不再由各服务重复实现：

    prepare(ctx)                 技能经工具 / 参数备好 prompt，或在调用前就判定降级
      └─ blocked?  ── 是 ──► 返回降级结果（不调用 LLM），记账 status=blocked:*
    prompt_fingerprint           易变值占位后 sha256（volatile 由技能声明）
      └─ 未强制刷新且输入未变 ──► 直接复用缓存，记账 status=skipped_unchanged
    gateway.invoke(llm, prompt)  唯一真实模型调用：预算 / 重试 / 次数统计
      └─ 预算用尽 / 未配置 / 调用异常 ──► 技能 fallback，记账 budget_exceeded / unavailable
    skill.parse(response, ctx)   统一 JSON 提取 + 技能自己的结构校验 / 清洗
      └─ 解析成功且 has_content ──► 记录输入指纹（下次同输入可跳过）
    记账 RunRecord（run_id / 技能 / 代际 / 状态 / 耗时 / 调用数 / 工具）
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Dict, Optional

from loguru import logger

from app.harness import ledger
from app.harness.contracts import (
    HarnessContext,
    ParseOutcome,
    PromptPlan,
    RunRecord,
    Skill,
)
from app.harness.registry import SkillRegistry
from app.harness.tools import ToolRegistry
from app.services import llm_gate, llm_provider


class HarnessRuntime:
    def __init__(
        self,
        registry: SkillRegistry,
        tools: ToolRegistry,
        *,
        gateway: Any = None,
        ledger_writer: Any = None,
    ) -> None:
        self.registry = registry
        self.tools = tools
        if gateway is None:
            from app.harness.gateway import gateway as _gateway

            gateway = _gateway
        self.gateway = gateway
        self._record = ledger_writer or ledger.record_run

    # ------------------------------------------------------------------ #
    # 对外入口
    # ------------------------------------------------------------------ #
    def execute(
        self,
        skill: Skill,
        ctx: HarnessContext,
        *,
        force: bool = False,
        raise_errors: bool = False,
    ) -> Dict[str, Any]:
        """执行一个技能并把结果（或降级结构）返回给调用方。

        默认永不抛异常（降级为空结构）；``raise_errors=True`` 时调用失败
        （预算用尽 / 模型调用异常）会在记账后原样抛出，供需要区分失败原因的
        调用方（如消息翻译报告）使用。
        """
        spec = skill.spec
        ctx.skill_id = spec.id
        if ctx._tool_runner is None:
            ctx._tool_runner = self.tools.call
        generation_id = ctx.generation or self.registry.generation.generation_id
        ctx.generation = generation_id

        run_id = uuid.uuid4().hex[:12]
        started_at = _now_iso()
        t0 = time.perf_counter()
        status = "error"
        llm_calls = 0
        fingerprint: Optional[str] = None
        error: Optional[str] = None
        detail = ""

        try:
            # ---------------------------------------------------------- #
            # 1) 技能准备 prompt（或用 blocked 计划在调用前就降级）
            # ---------------------------------------------------------- #
            try:
                plan: PromptPlan = skill.prepare(ctx)
            except Exception as exc:  # noqa: BLE001
                status, error, detail = "error", type(exc).__name__, str(exc)[:200]
                logger.exception(f"[Harness] {spec.id} prepare 异常：{exc}")
                return skill.fallback(ctx)

            if plan.blocked:
                status = plan.blocked_status or "blocked"
                detail = plan.blocked_reason
                if plan.blocked_payload is not None:
                    return plan.blocked_payload
                return skill.fallback(ctx)

            prompt = plan.prompt

            # ---------------------------------------------------------- #
            # 2) 输入指纹门控：输入未变且未强制刷新 → 复用缓存
            # ---------------------------------------------------------- #
            if spec.uses_fingerprint_gate:
                fingerprint = llm_gate.prompt_fingerprint(prompt, volatile=plan.volatile)
                if not force:
                    skipped = llm_gate.gate.skip_if_unchanged(
                        spec.cache_key, fingerprint, ctx.cache
                    )
                    if skipped is not None:
                        status = "skipped_unchanged"
                        return skipped

            # ---------------------------------------------------------- #
            # 3) 唯一真实模型调用（预算 / 重试 / 次数统计都在网关里）
            # ---------------------------------------------------------- #
            try:
                llm = ctx.llm
                if llm is None and ctx.llm_factory is not None:
                    llm = ctx.llm_factory()
                if llm is None:
                    llm = self.gateway.create_llm(
                        temperature=spec.temperature,
                        max_output_tokens=spec.max_output_tokens,
                    )
                result = self.gateway.invoke(llm, prompt)
            except llm_gate.LLMBudgetExceeded as exc:
                status, error, detail = "budget_exceeded", "LLMBudgetExceeded", str(exc)[:200]
                logger.warning(f"[Harness] {spec.id} 每日预算用尽，降级为空结果")
                if raise_errors:
                    raise
                return skill.fallback(ctx)
            except Exception as exc:  # noqa: BLE001 —— 模型不可用一律降级
                status = (
                    "not_configured"
                    if not llm_provider.is_configured()
                    else "unavailable"
                )
                error, detail = type(exc).__name__, str(exc)[:200]
                logger.error(f"[Harness] {spec.id} 模型调用失败（{error}）：{exc}")
                if raise_errors:
                    raise
                return skill.fallback(ctx)

            llm_calls = getattr(result, "calls", 1) or 1
            response = getattr(result, "response", result)

            # ---------------------------------------------------------- #
            # 4) 解析 + 技能自己的校验；成功才记录输入指纹
            # ---------------------------------------------------------- #
            try:
                outcome: ParseOutcome = skill.parse(response, ctx)
            except Exception as exc:  # noqa: BLE001
                status, error, detail = "error", type(exc).__name__, str(exc)[:200]
                logger.exception(f"[Harness] {spec.id} parse 异常：{exc}")
                return skill.fallback(ctx)

            payload = outcome.payload
            if outcome.parsed_ok and (
                outcome.has_content or not spec.requires_content
            ):
                if spec.uses_fingerprint_gate and fingerprint:
                    llm_gate.gate.record(spec.cache_key, fingerprint)
                # 成功产出即写入调用方给的缓存：下次同输入可直接由门控复用。
                # 服务层随后仍可按自己的响应契约补 metadata 再覆盖同一 key。
                if ctx.cache is not None:
                    try:
                        ctx.cache.set(payload)
                    except Exception as exc:  # noqa: BLE001 —— 缓存写失败不影响返回
                        logger.warning(f"[Harness] {spec.id} 写缓存失败：{exc}")
                status = "succeeded"
            else:
                status = "degraded"
                try:
                    detail = llm_provider.describe_completion(response)
                except Exception:  # noqa: BLE001
                    detail = ""
            return payload

        except Exception as exc:  # noqa: BLE001 —— 兜底：任何意外都不能炸掉接口
            status, error, detail = "error", type(exc).__name__, str(exc)[:200]
            logger.exception(f"[Harness] {spec.id} 运行异常：{exc}")
            if raise_errors:
                raise
            try:
                return skill.fallback(ctx)
            except Exception:  # noqa: BLE001
                return {}

        finally:
            finished_at = _now_iso()
            duration_ms = int((time.perf_counter() - t0) * 1000)
            record = RunRecord(
                run_id=run_id,
                skill_id=spec.id,
                generation=generation_id,
                status=status,
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                llm_calls=llm_calls,
                fingerprint=fingerprint,
                error=error,
                detail=detail,
                tools=[str(item.get("tool", "")) for item in ctx.tool_calls],
            )
            try:
                self._record(record.to_dict())
            except Exception as exc:  # noqa: BLE001 —— 账本失败不影响结果返回
                logger.warning(f"[Harness] 记录运行账本失败：{exc}")

    def execute_id(
        self,
        skill_id: str,
        ctx: HarnessContext,
        *,
        force: bool = False,
    ) -> Dict[str, Any]:
        """按技能 id 从注册表取技能并执行。"""
        return self.execute(self.registry.get(skill_id), ctx, force=force)


def _now_iso() -> str:
    from app.utils import timeutil

    return timeutil.now_iso()