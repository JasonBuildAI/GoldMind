"""Harness 架构守卫：契约 / 注册表代际 / 工具 / 运行时 / 账本 / 观测接口。

这些测试不联外网、不真的调用模型：
- 运行时用假网关（可控响应 / 异常）+ 假技能，验证「门控 → 调用 → 解析 → 记账」的固定流程；
- 代际快照用内存注册表，验证内容寻址（内容变 → 哈希变）；
- 观测接口用 FastAPI TestClient，验证清单与账本可读。
"""
from __future__ import annotations

import pytest

from app.harness.contracts import (
    HarnessContext,
    ParseOutcome,
    PromptPlan,
    SkillSpec,
    ToolSpec,
)
from app.harness.gateway import GatewayResult
from app.harness.parsing import extract_json_object
from app.harness.registry import SkillRegistry, get_generation, get_registry, get_runtime
from app.harness.runtime import HarnessRuntime
from app.harness.tools import ToolRegistry, build_builtin_tools
from app.services import llm_gate
from app.services.cache_manager import CacheManager


# --------------------------------------------------------------------------- #
# 测试替身
# --------------------------------------------------------------------------- #
class _FakeResponse:
    def __init__(self, content: str) -> None:
        self.content = content
        self.usage_metadata = {}

    def __bool__(self):  # 假的「空响应」不会被误判为缺失
        return True


class _FakeGateway:
    def __init__(self, content: str = "{}", exc: Exception | None = None) -> None:
        self.content = content
        self.exc = exc
        self.calls = 0
        self.prompts: list[str] = []

    def create_llm(self, **kwargs):
        return object()

    def invoke(self, llm, prompt):
        self.calls += 1
        self.prompts.append(prompt)
        if self.exc is not None:
            raise self.exc
        return GatewayResult(response=_FakeResponse(self.content), calls=1)


class _EchoSkill:
    spec = SkillSpec(
        id="echo",
        title="回声",
        description="仅测试用",
        tools=(),
        cache_key="echo",
        uses_fingerprint_gate=True,
    )

    def prompt_digest(self) -> str:
        return "echo-v1"

    def prepare(self, ctx: HarnessContext) -> PromptPlan:
        if ctx.param("blocked"):
            return PromptPlan(
                blocked=True,
                blocked_status="blocked:no_news",
                blocked_payload={"items": [], "blocked": True},
                blocked_reason="test blocked",
            )
        return PromptPlan(
            prompt="echo:" + str(ctx.param("q", "")),
            volatile=tuple(ctx.param("volatile", ())),
        )

    def parse(self, response, ctx: HarnessContext) -> ParseOutcome:
        data = extract_json_object(getattr(response, "content", ""))
        if data is None:
            return ParseOutcome(payload={"items": []}, parsed_ok=False, has_content=False)
        return ParseOutcome(
            payload=data, parsed_ok=True, has_content=bool(data.get("items"))
        )

    def fallback(self, ctx: HarnessContext):
        return {"items": [], "fallback": True}


def _runtime(gateway: _FakeGateway, records: list, tools: ToolRegistry | None = None):
    registry = SkillRegistry()
    registry.register(_EchoSkill())
    tools = tools or ToolRegistry()
    registry.attach_tools(tools.specs())
    runtime = HarnessRuntime(
        registry,
        tools,
        gateway=gateway,
        ledger_writer=records.append,
    )
    return runtime, registry


# --------------------------------------------------------------------------- #
# 运行时固定流程
# --------------------------------------------------------------------------- #
@pytest.mark.unit
def test_runtime_calls_model_records_fingerprint_and_skips_next_time():
    records: list = []
    gateway = _FakeGateway('{"items": [1]}')
    runtime, _ = _runtime(gateway, records)
    skill = _EchoSkill()
    cache = CacheManager("echo", ttl=3600)

    first = runtime.execute(
        skill, HarnessContext(skill_id="echo", cache=cache, params={"q": "a"})
    )
    assert first == {"items": [1]}
    assert gateway.calls == 1
    assert records[-1]["status"] == "succeeded"
    assert records[-1]["llm_calls"] == 1
    assert records[-1]["generation"].startswith("gen-")
    assert records[-1]["fingerprint"]

    # 输入未变 → 直接复用缓存，不再调用模型
    second = runtime.execute(
        skill, HarnessContext(skill_id="echo", cache=cache, params={"q": "a"})
    )
    assert second == first
    assert gateway.calls == 1
    assert records[-1]["status"] == "skipped_unchanged"

    # force=True 绕过门控
    runtime.execute(
        skill,
        HarnessContext(skill_id="echo", cache=cache, params={"q": "a"}),
        force=True,
    )
    assert gateway.calls == 2


@pytest.mark.unit
def test_runtime_declared_volatile_values_do_not_change_fingerprint():
    records: list = []
    gateway = _FakeGateway('{"items": [1]}')
    runtime, _ = _runtime(gateway, records)
    skill = _EchoSkill()
    cache = CacheManager("echo", ttl=3600)

    runtime.execute(
        skill,
        HarnessContext(
            skill_id="echo", cache=cache, params={"q": "a", "volatile": ("12:00",)}
        ),
    )
    runtime.execute(
        skill,
        HarnessContext(
            skill_id="echo", cache=cache, params={"q": "a", "volatile": ("12:01",)}
        ),
    )
    assert gateway.calls == 1, "volatile 值变化不应改变输入指纹"
    # 但 prompt 文本确实随 volatile 之外的内容变时，指纹要变
    runtime.execute(
        skill, HarnessContext(skill_id="echo", cache=cache, params={"q": "b"})
    )
    assert gateway.calls == 2


@pytest.mark.unit
def test_runtime_empty_payload_is_treated_as_failure_and_retried():
    records: list = []
    gateway = _FakeGateway('{"items": []}')
    runtime, _ = _runtime(gateway, records)
    skill = _EchoSkill()
    cache = CacheManager("echo", ttl=3600)

    runtime.execute(skill, HarnessContext(skill_id="echo", cache=cache, params={"q": "a"}))
    assert records[-1]["status"] == "degraded"
    runtime.execute(skill, HarnessContext(skill_id="echo", cache=cache, params={"q": "a"}))
    assert gateway.calls == 2, "空结果不得记录指纹，下一轮必须重试"


@pytest.mark.unit
def test_runtime_parse_failure_falls_back_and_never_records_fingerprint():
    records: list = []
    gateway = _FakeGateway("不是 JSON")
    runtime, _ = _runtime(gateway, records)
    skill = _EchoSkill()
    cache = CacheManager("echo", ttl=3600)

    result = runtime.execute(
        skill, HarnessContext(skill_id="echo", cache=cache, params={"q": "a"})
    )
    assert result == {"items": []}
    assert records[-1]["status"] == "degraded"
    assert not llm_gate.gate.is_unchanged("echo", records[-1]["fingerprint"])


@pytest.mark.unit
def test_runtime_blocked_plan_never_calls_the_model():
    records: list = []
    gateway = _FakeGateway('{"items": [1]}')
    runtime, _ = _runtime(gateway, records)

    result = runtime.execute(
        _EchoSkill(), HarnessContext(skill_id="echo", params={"blocked": True})
    )
    assert result == {"items": [], "blocked": True}
    assert gateway.calls == 0
    assert records[-1]["status"] == "blocked:no_news"
    assert records[-1]["llm_calls"] == 0


@pytest.mark.unit
def test_runtime_budget_exceeded_falls_back():
    records: list = []
    gateway = _FakeGateway(exc=llm_gate.LLMBudgetExceeded("当日预算用尽"))
    runtime, _ = _runtime(gateway, records)

    result = runtime.execute(_EchoSkill(), HarnessContext(skill_id="echo", params={"q": "a"}))
    assert result == {"items": [], "fallback": True}
    assert records[-1]["status"] == "budget_exceeded"
    assert records[-1]["error"] == "LLMBudgetExceeded"


@pytest.mark.unit
def test_runtime_call_failure_falls_back_unless_raise_errors():
    records: list = []
    gateway = _FakeGateway(exc=RuntimeError("boom"))
    runtime, _ = _runtime(gateway, records)
    skill = _EchoSkill()

    result = runtime.execute(skill, HarnessContext(skill_id="echo", params={"q": "a"}))
    assert result == {"items": [], "fallback": True}
    assert records[-1]["status"] in ("unavailable", "not_configured")

    with pytest.raises(RuntimeError):
        runtime.execute(
            skill,
            HarnessContext(skill_id="echo", params={"q": "a"}),
            raise_errors=True,
        )


# --------------------------------------------------------------------------- #
# 工具层
# --------------------------------------------------------------------------- #
@pytest.mark.unit
def test_tool_registry_dispatches_and_records_tool_calls():
    tools = ToolRegistry()
    tools.register(
        ToolSpec(id="echo_tool", title="回声工具", description="test"),
        lambda ctx, **kw: {"got": kw},
    )
    records: list = []
    runtime, registry = _runtime(_FakeGateway('{"items": [1]}'), records, tools=tools)

    class _ToolSkill(_EchoSkill):
        spec = SkillSpec(
            id="echo_tool_skill",
            title="t",
            description="test",
            tools=("echo_tool",),
            cache_key="echo_tool_skill",
        )

        def prepare(self, ctx):
            self.tool_result = ctx.tool("echo_tool", value=42)
            return PromptPlan(prompt="x")

    skill = _ToolSkill()
    runtime.execute(skill, HarnessContext(skill_id="echo_tool_skill"))
    assert skill.tool_result == {"got": {"value": 42}}
    assert records[-1]["tools"] == ["echo_tool"]

    with pytest.raises(KeyError):
        runtime.tools.call("missing_tool", HarnessContext(skill_id="x"))


@pytest.mark.unit
def test_builtin_news_window_tool_reads_analysis_news(db_session, seed_news):
    from app.harness.contracts import HarnessContext

    tools = build_builtin_tools()
    assert {"news_window", "price_context", "price_window", "recent_prices"} <= set(tools.ids())
    seed_news(count=2, hours_ago=1)
    ctx = HarnessContext(skill_id="test", db=db_session)
    packet = tools.call("news_window", ctx, hours=24)
    assert packet["count"] >= 2
    assert packet["block"]


# --------------------------------------------------------------------------- #
# 注册表与代际
# --------------------------------------------------------------------------- #
@pytest.mark.unit
def test_builtin_registry_covers_all_analysis_skills_and_keys_align():
    registry = get_registry()
    runtime = get_runtime()
    ids = set(registry.ids())
    assert {
        "bullish_factors",
        "bearish_factors",
        "institution_predictions",
        "investment_advice",
        "market_summary",
        "news_translation",
    } <= ids

    from app.services import (
        bearish_factor_service,
        bullish_factor_service,
        institution_prediction_service,
        investment_advice_service,
        market_summary_service,
    )

    pairs = {
        "bullish_factors": bullish_factor_service.BullishFactorService._ANALYSIS_KEY,
        "bearish_factors": bearish_factor_service.BearishFactorService._ANALYSIS_KEY,
        "institution_predictions": institution_prediction_service.InstitutionPredictionService._ANALYSIS_KEY,
        "investment_advice": investment_advice_service.InvestmentAdviceService._ANALYSIS_KEY,
        "market_summary": market_summary_service.MarketSummaryService._ANALYSIS_KEY,
    }
    for skill_id, key in pairs.items():
        assert registry.get(skill_id).spec.cache_key == key

    # 技能声明的每个工具都必须真实注册在工具层
    for skill in registry.skills():
        for tool_id in skill.spec.tools:
            assert runtime.tools.has(tool_id), f"{skill.spec.id} 声明了不存在的工具 {tool_id}"


@pytest.mark.unit
def test_generation_is_content_addressed_and_changes_with_registry():
    registry = SkillRegistry()
    tools = build_builtin_tools()
    registry.attach_tools(tools.specs())
    registry.register(_EchoSkill())
    first = registry.generation
    assert first.generation_id.startswith("gen-")
    assert registry.generation is first, "未变更时应复用同一代际快照"

    # 新注册一个技能 → 代际哈希必须变
    class _SecondSkill(_EchoSkill):
        spec = SkillSpec(id="echo2", title="回声2", description="test", cache_key="echo2")

    registry.register(_SecondSkill())
    second = registry.generation
    assert second.generation_id != first.generation_id
    assert set(second.skill_ids()) == {"echo", "echo2"}


@pytest.mark.unit
def test_register_rejects_duplicate_and_keyless_gated_skill():
    registry = SkillRegistry()
    registry.register(_EchoSkill())
    with pytest.raises(ValueError):
        registry.register(_EchoSkill())

    class _BadSkill(_EchoSkill):
        spec = SkillSpec(
            id="bad", title="坏", description="t", cache_key="", uses_fingerprint_gate=True
        )

    with pytest.raises(ValueError):
        registry.register(_BadSkill())


@pytest.mark.unit
def test_builtin_generation_lists_skills_and_tools():
    generation = get_generation()
    payload = generation.to_dict()
    assert payload["skill_count"] >= 6
    assert payload["tool_count"] >= 4
    assert all(entry["prompt_digest"] for entry in payload["skills"])


# --------------------------------------------------------------------------- #
# 账本
# --------------------------------------------------------------------------- #
@pytest.mark.unit
def test_ledger_appends_reads_and_summarizes():
    from app.harness import ledger

    for i, status in enumerate(("succeeded", "skipped_unchanged", "succeeded")):
        ledger.record_run(
            {
                "run_id": f"r{i}",
                "skill_id": "bullish_factors",
                "generation": "gen-x",
                "status": status,
                "started_at": "2026-01-01T00:00:00+08:00",
                "finished_at": "2026-01-01T00:00:01+08:00",
                "duration_ms": 10,
                "llm_calls": 1 if status == "succeeded" else 0,
            }
        )
    recent = ledger.recent_runs(limit=2)
    assert [item["run_id"] for item in recent] == ["r2", "r1"]
    summary = ledger.summarize_runs()
    assert summary["total"] == 3
    assert summary["by_status"] == {"succeeded": 2, "skipped_unchanged": 1}
    assert summary["last_run"]["run_id"] == "r2"


# --------------------------------------------------------------------------- #
# 观测接口
# --------------------------------------------------------------------------- #
@pytest.mark.unit
def test_harness_status_endpoint_exposes_generation_and_runs(client):
    resp = client.get("/api/gold/harness")
    assert resp.status_code == 200
    body = resp.json()
    assert body["generation"]["generation_id"].startswith("gen-")
    assert body["generation"]["skill_count"] >= 6
    assert "ledger" in body and "gate" in body

    skills = client.get("/api/gold/harness/skills").json()
    assert len(skills["skills"]) == body["generation"]["skill_count"]

    runs = client.get("/api/gold/harness/runs?limit=5")
    assert runs.status_code == 200
    assert isinstance(runs.json()["runs"], list)