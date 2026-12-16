"""Harness 契约层：技能 / 工具 / 运行上下文 / 运行记录 / 代际快照。

所有类型都是纯数据或 Protocol，不依赖 FastAPI / SQLAlchemy / LLM 客户端，
因此可以在不连库、不出网的情况下单独测试。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol, Tuple


@dataclass(frozen=True)
class SkillSpec:
    """一个分析能力的声明式契约。

    技能只描述「要什么工具、怎么问模型、怎么收结果」；执行（输入指纹门控、
    每日预算、重试、解析失败降级、运行账本）由 harness 运行时统一负责。
    """

    id: str
    title: str
    description: str
    version: str = "1.0.0"
    # 依赖的数据工具 id（登记在 ToolRegistry，同时出现在代际清单里）
    tools: Tuple[str, ...] = ()
    # 缓存与输入指纹门控键（= CacheManager 的 key；必须与 Service._ANALYSIS_KEY 一致）
    cache_key: str = ""
    temperature: float = 0.7
    max_output_tokens: Optional[int] = None
    # 是否启用输入指纹门控（消息翻译每次都是新条目，不需要）
    uses_fingerprint_gate: bool = True
    # 是否需要「有实质内容」才算成功并记录指纹
    requires_content: bool = True

    def manifest_entry(self, prompt_digest: str = "") -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "version": self.version,
            "tools": list(self.tools),
            "cache_key": self.cache_key,
            "temperature": self.temperature,
            "uses_fingerprint_gate": self.uses_fingerprint_gate,
            "requires_content": self.requires_content,
            "prompt_digest": prompt_digest,
        }


@dataclass(frozen=True)
class ToolSpec:
    """数据工具的声明。"""

    id: str
    title: str
    description: str
    category: str = "data"

    def manifest_entry(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
        }


@dataclass
class PromptPlan:
    """技能 prepare 的结果：要么给出可调用的 prompt，要么在调用前就确定降级。"""

    prompt: str = ""
    volatile: Tuple[Any, ...] = ()
    blocked: bool = False
    blocked_status: str = "blocked"
    blocked_payload: Optional[Dict[str, Any]] = None
    blocked_reason: str = ""


@dataclass
class ParseOutcome:
    """技能 parse 的结果：payload + 是否解析成功 + 是否有可展示的实质内容。"""

    payload: Dict[str, Any]
    parsed_ok: bool
    has_content: bool


@dataclass
class HarnessContext:
    """一次运行的上下文（数据库会话、输入参数、显式 LLM 实例、缓存句柄）。"""

    skill_id: str
    generation: str = ""
    db: Any = None
    params: Dict[str, Any] = field(default_factory=dict)
    llm: Any = None
    # 延迟构造 LLM 的回调（宿主适配层传 `lambda: self.llm`）：
    # - 不会在「无新闻不调用」的路径上提前触发客户端构造（未配置时构造会抛异常）
    # - 测试里替换分析器的 `llm` 属性（spy）仍然生效
    llm_factory: Any = None
    cache: Any = None
    _tool_runner: Any = None
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)

    def param(self, key: str, default: Any = None) -> Any:
        return self.params.get(key, default)

    def has_param(self, key: str) -> bool:
        return key in self.params

    def tool(self, tool_id: str, **kwargs: Any) -> Any:
        """按需调用数据工具；调用记录进 tool_calls，供账本追溯。"""
        if self._tool_runner is None:
            raise RuntimeError(
                f"HarnessContext 未绑定工具注册表，无法调用工具 {tool_id}"
            )
        result = self._tool_runner(tool_id, self, **kwargs)
        self.tool_calls.append({"tool": tool_id})
        return result


@dataclass
class RunRecord:
    """一次技能运行的结果记录（写入追加式账本）。"""

    run_id: str
    skill_id: str
    generation: str
    status: str
    started_at: str
    finished_at: str
    duration_ms: int
    llm_calls: int = 0
    fingerprint: Optional[str] = None
    error: Optional[str] = None
    detail: str = ""
    tools: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "skill_id": self.skill_id,
            "generation": self.generation,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_ms": self.duration_ms,
            "llm_calls": self.llm_calls,
            "fingerprint": self.fingerprint,
            "error": self.error,
            "detail": self.detail,
            "tools": list(self.tools),
        }


@dataclass(frozen=True)
class Generation:
    """不可变代际快照：某一刻注册表中的全部技能与工具清单 + 内容哈希。

    与 Hearth OS 的 generation 同一思路：配置变化才会产生新代际；运行中的
    请求始终读启动时的那份快照（这里以不可变 dataclass + 内容哈希表达），
    任何人问「现在系统里有哪些分析能力、版本是什么」都只需看这一份清单。
    """

    generation_id: str
    created_at: str
    skills: Tuple[Dict[str, Any], ...] = ()
    tools: Tuple[Dict[str, Any], ...] = ()

    def skill_ids(self) -> Tuple[str, ...]:
        return tuple(entry["id"] for entry in self.skills)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "generation_id": self.generation_id,
            "created_at": self.created_at,
            "skill_count": len(self.skills),
            "tool_count": len(self.tools),
            "skills": [dict(entry) for entry in self.skills],
            "tools": [dict(entry) for entry in self.tools],
        }


class Skill(Protocol):
    """技能协议：每个分析能力实现这四件事。"""

    spec: SkillSpec

    def prompt_digest(self) -> str: ...

    def prepare(self, ctx: HarnessContext) -> PromptPlan: ...

    def parse(self, response: Any, ctx: HarnessContext) -> ParseOutcome: ...

    def fallback(self, ctx: HarnessContext) -> Dict[str, Any]: ...