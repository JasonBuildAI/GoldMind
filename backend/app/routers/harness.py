"""Harness 运行时观测接口：代际清单、运行账本与门控快照（只读，不调用模型）。"""
from fastapi import APIRouter, Query

from app.harness import get_generation
from app.harness import ledger as harness_ledger
from app.services import llm_gate

router = APIRouter()


@router.get("/harness")
async def get_harness_status():
    """Harness 运行时总览：当前代际（技能 / 工具清单与内容哈希）、运行账本汇总与门控快照（只读，不调用模型）。"""
    generation = get_generation()
    return {
        "generation": generation.to_dict(),
        "ledger": harness_ledger.summarize_runs(),
        "gate": llm_gate.gate.snapshot(),
    }


@router.get("/harness/skills")
async def list_harness_skills():
    """Harness 技能清单：每个分析能力的 id、版本、依赖工具、门控开关与提示词摘要（只读，不调用模型）。"""
    generation = get_generation()
    return {
        "generation_id": generation.generation_id,
        "skills": [dict(entry) for entry in generation.skills],
    }


@router.get("/harness/runs")
async def list_harness_runs(limit: int = Query(default=20, ge=1, le=200)):
    """Harness 最近运行记录（新的在前）：状态、耗时、调用次数、指纹与失败原因（只读，不调用模型）。"""
    return {"runs": harness_ledger.recent_runs(limit=limit)}