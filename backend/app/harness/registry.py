"""技能注册表与不可变代际（Generation）快照。

- 技能注册 = 往注册表里登记一个实现 ``Skill`` 协议的对象；重复 id 直接报错。
- 代际 = 当前全部技能 + 工具清单的内容哈希快照。清单里带每个技能的
  prompt 摘要（prompt 一改哈希就变），因此「线上跑的是哪一版提示词」有据可查。
- 注册表、工具与运行时都是进程级单例，由 ``get_registry / get_runtime`` 暴露。
"""
from __future__ import annotations

import hashlib
import json
import threading
from typing import Any, Dict, List, Optional, Tuple

from app.harness.contracts import Generation, Skill, SkillSpec, ToolSpec
from app.utils import timeutil


class SkillRegistry:
    def __init__(self) -> None:
        self._skills: Dict[str, Skill] = {}
        self._tool_specs: Tuple[ToolSpec, ...] = ()
        self._generation: Optional[Generation] = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ #
    # 注册
    # ------------------------------------------------------------------ #
    def register(self, skill: Skill) -> None:
        spec = skill.spec
        if not getattr(spec, "id", ""):
            raise ValueError("技能必须带非空 spec.id")
        if spec.uses_fingerprint_gate and not spec.cache_key:
            raise ValueError(f"技能 {spec.id} 启用了指纹门控但没有声明 cache_key")
        with self._lock:
            if spec.id in self._skills:
                raise ValueError(f"重复注册技能：{spec.id}")
            self._skills[spec.id] = skill
            self._generation = None

    def attach_tools(self, specs: List[ToolSpec]) -> None:
        with self._lock:
            self._tool_specs = tuple(sorted(specs, key=lambda item: item.id))
            self._generation = None

    # ------------------------------------------------------------------ #
    # 查询
    # ------------------------------------------------------------------ #
    def get(self, skill_id: str) -> Skill:
        if skill_id not in self._skills:
            raise KeyError(f"未注册的技能：{skill_id}")
        return self._skills[skill_id]

    def has(self, skill_id: str) -> bool:
        return skill_id in self._skills

    def ids(self) -> List[str]:
        return sorted(self._skills)

    def skills(self) -> List[Skill]:
        return [self._skills[key] for key in sorted(self._skills)]

    # ------------------------------------------------------------------ #
    # 代际快照
    # ------------------------------------------------------------------ #
    @property
    def generation(self) -> Generation:
        if self._generation is None:
            with self._lock:
                if self._generation is None:
                    self._generation = self._build_generation()
        return self._generation

    def _build_generation(self) -> Generation:
        entries: List[Dict[str, Any]] = []
        for skill_id in sorted(self._skills):
            skill = self._skills[skill_id]
            try:
                digest = skill.prompt_digest()
            except Exception:  # noqa: BLE001 —— 摘要失败不该让清单接口崩
                digest = ""
            entries.append(skill.spec.manifest_entry(prompt_digest=digest))
        tool_entries = [spec.manifest_entry() for spec in self._tool_specs]
        payload = json.dumps(
            {"skills": entries, "tools": tool_entries},
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
        return Generation(
            generation_id=f"gen-{digest}",
            created_at=timeutil.now_iso(),
            skills=tuple(entries),
            tools=tuple(tool_entries),
        )


# --------------------------------------------------------------------------- #
# 进程级单例
# --------------------------------------------------------------------------- #
_REGISTRY: Optional[SkillRegistry] = None
_RUNTIME: Any = None
# 可重入：get_runtime() 持锁期间会调用 get_registry()
_SINGLETON_LOCK = threading.RLock()


def get_registry() -> SkillRegistry:
    global _REGISTRY
    if _REGISTRY is None:
        with _SINGLETON_LOCK:
            if _REGISTRY is None:
                registry = SkillRegistry()
                from app.harness.skills import register_builtin_skills

                register_builtin_skills(registry)
                _REGISTRY = registry
    return _REGISTRY


def get_runtime():
    global _RUNTIME
    if _RUNTIME is None:
        with _SINGLETON_LOCK:
            if _RUNTIME is None:
                from app.harness.gateway import gateway
                from app.harness.runtime import HarnessRuntime
                from app.harness.tools import build_builtin_tools

                registry = get_registry()
                tools = build_builtin_tools()
                registry.attach_tools(tools.specs())
                _RUNTIME = HarnessRuntime(registry, tools, gateway=gateway)
    return _RUNTIME


def get_generation() -> Generation:
    return get_runtime().registry.generation


def reset_singletons() -> None:
    """仅供测试：清空进程级注册表 / 运行时 / 代际缓存。"""
    global _REGISTRY, _RUNTIME
    with _SINGLETON_LOCK:
        _REGISTRY = None
        _RUNTIME = None