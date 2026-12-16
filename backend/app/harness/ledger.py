"""运行账本：追加式记录每次技能运行（运行号 / 技能 / 代际 / 状态 / 耗时 / 调用数）。

与 Hearth OS 的 operation ledger 同一角色：出了问题先看账本 —— 这次运行是
「输入没变跳过」「预算用尽降级」「解析失败」还是「成功」一目了然，不再只能
翻散落在各服务里的日志行。文件落在 ``CACHE_DIR/harness_runs.jsonl``
（与缓存同目录、同样被 gitignore）；只保留最近若干行，避免无限增长。
任何读写异常都只记警告，绝不拖垮分析本身。
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, List

from loguru import logger

LEDGER_NAME = "harness_runs.jsonl"
MAX_LEDGER_LINES = 400
_TRIM_THRESHOLD = 600
_LOCK = threading.Lock()


def _ledger_path() -> Path:
    # 延迟导入：cache_manager 解析 CACHE_DIR（含测试覆盖），避免循环导入。
    from app.services import cache_manager

    return Path(cache_manager.CACHE_DIR) / LEDGER_NAME


def record_run(record: Dict[str, Any]) -> None:
    """追加一行运行记录；超过阈值时裁掉最旧的，只保留最近 MAX_LEDGER_LINES 行。"""
    path = _ledger_path()
    line = json.dumps(record, ensure_ascii=False)
    with _LOCK:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
            _maybe_trim(path)
        except OSError as exc:
            logger.warning(f"[HarnessLedger] 写运行账本失败（{path}）：{exc}")


def _maybe_trim(path: Path) -> None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    if len(lines) <= _TRIM_THRESHOLD:
        return
    kept = lines[-MAX_LEDGER_LINES:]
    tmp = path.with_suffix(".tmp")
    tmp.write_text("\n".join(kept) + "\n", encoding="utf-8")
    tmp.replace(path)


def recent_runs(limit: int = 20) -> List[Dict[str, Any]]:
    """最近 limit 条运行记录（新的在前）；文件不存在或损坏时返回 []。"""
    path = _ledger_path()
    try:
        raw = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out: List[Dict[str, Any]] = []
    for line in reversed(raw):
        if len(out) >= max(0, int(limit)):
            break
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            out.append(item)
    return out


def summarize_runs() -> Dict[str, Any]:
    """账本汇总：总数、按状态 / 技能计数、最近一次运行。"""
    path = _ledger_path()
    try:
        raw = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        raw = []
    by_status: Dict[str, int] = {}
    by_skill: Dict[str, int] = {}
    total = 0
    last: Dict[str, Any] | None = None
    for line in raw:
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict):
            continue
        total += 1
        status = str(item.get("status") or "unknown")
        skill = str(item.get("skill_id") or "unknown")
        by_status[status] = by_status.get(status, 0) + 1
        by_skill[skill] = by_skill.get(skill, 0) + 1
        last = item
    return {
        "total": total,
        "by_status": by_status,
        "by_skill": by_skill,
        "last_run": last,
    }