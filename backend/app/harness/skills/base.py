"""技能基类：prompt 摘要的统一实现。"""
from __future__ import annotations

import hashlib

from app.harness.contracts import SkillSpec


class PromptSkill:
    """带静态模板的技能基类；``prompt_digest`` 取模板的 sha256 前 16 位。

    模板一改，代际清单里的 prompt_digest 与 generation_id 都会变 ——
    「线上跑的是哪一版提示词」因此有据可查。
    """

    spec: SkillSpec
    template: str = ""
    # 没有单一静态模板的技能（由多个片段格式化）覆盖这个摘要来源
    digest_source: str = ""

    def prompt_digest(self) -> str:
        source = self.template or self.digest_source or self.spec.id
        return hashlib.sha256(source.encode("utf-8")).hexdigest()[:16]