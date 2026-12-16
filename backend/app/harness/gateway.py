"""模型网关：harness 里唯一发起真实 LLM 调用的地方。

职责收紧到一件事：把一次 prompt 变成一次模型响应，并如实报告花了几次调用。
输入指纹去重、缓存复用、解析校验与降级由 ``app.harness.runtime`` 统一编排；
客户端构造仍走 ``app.services.llm_provider`` 这一个出口（红线 3），
每日预算与两类可重试故障（content_filter / length）继续由
``llm_provider.invoke_with_retries`` 守卫。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from app.services import llm_gate, llm_provider


@dataclass
class GatewayResult:
    response: Any
    # 本次网关调用实际触发的模型调用次数（含 content_filter / length 重试）
    calls: int = 1


class ModelGateway:
    def create_llm(
        self,
        *,
        temperature: float = 0.7,
        max_output_tokens: Optional[int] = None,
    ) -> Any:
        """按技能声明的温度 / 输出上限构造客户端（未配置时抛 RuntimeError）。"""
        return llm_provider.get_chat_llm(
            temperature=temperature, max_tokens=max_output_tokens
        )

    def invoke(self, llm: Any, prompt: str) -> GatewayResult:
        """唯一真实调用入口：先记调用前计数，再走统一重试封装，最后算差值。"""
        try:
            before = llm_gate.gate.calls_today()
        except Exception:  # noqa: BLE001 —— 计数读不到不该挡住调用
            before = None
        response = llm_provider.invoke_with_retries(llm, prompt)
        calls = 1
        if before is not None:
            try:
                calls = max(1, llm_gate.gate.calls_today() - before)
            except Exception:  # noqa: BLE001
                calls = 1
        return GatewayResult(response=response, calls=calls)


gateway = ModelGateway()