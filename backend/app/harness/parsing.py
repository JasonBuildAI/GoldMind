"""模型输出的统一 JSON 提取。

五个分析服务此前各写了一份「先 json.loads、失败再找花括号 / 去代码围栏」
的解析代码，细节各不相同。这里收敛成一份：直解析 → 去 ```json 围栏 →
首尾花括号切片，返回 dict 或 None（调用方按各自约定降级，不抛异常）。
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_json_object(text: Any) -> Optional[Dict[str, Any]]:
    """从模型输出文本里尽力提取一个 JSON 对象；提取不到返回 None。"""
    if not isinstance(text, str):
        return None
    raw = text.strip()
    if not raw:
        return None

    # 1) 整段就是 JSON
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except (json.JSONDecodeError, ValueError):
        pass

    # 2) 被 ```json ... ``` 或 ``` ... ``` 包住
    for match in _FENCE_RE.finditer(raw):
        candidate = match.group(1).strip()
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except (json.JSONDecodeError, ValueError):
            continue

    # 3) 首尾花括号切片（模型在 JSON 前后加了说明文字）
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(raw[start:end + 1])
            if isinstance(parsed, dict):
                return parsed
        except (json.JSONDecodeError, ValueError):
            return None
    return None