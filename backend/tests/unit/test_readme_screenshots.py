"""截图资产与 `capture_screenshots.mjs` 的一致性守卫。

2026-12-16 起 README 不再展示截图（旧截图已过时），原先针对 README 引用的断言随之移除；
这里保留脚本 SHOTS 与磁盘文件的一一对应检查，避免目录与截图脚本分叉。
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SHOT_DIR = REPO_ROOT / "docs" / "images" / "screenshots"
SCRIPT = REPO_ROOT / "app" / "scripts" / "capture_screenshots.mjs"

SHOT_NAME = re.compile(r"\bname:\s*'([a-z0-9-]+)'")


def _script_shots() -> set[str]:
    names = SHOT_NAME.findall(SCRIPT.read_text(encoding="utf-8"))
    assert len(names) >= 15, f"只解析出 {len(names)} 个截图名，解析逻辑可能失效了"
    return set(names)


@pytest.mark.unit
def test_no_orphan_screenshots_on_disk():
    on_disk = {path.name[: -len(".png")] for path in SHOT_DIR.glob("*.png")}
    shots = _script_shots()
    assert on_disk == shots, (
        "docs/images/screenshots 里的文件与截图脚本对不上：\n"
        f"  目录里多出来：{sorted(on_disk - shots)}\n"
        f"  目录里缺：{sorted(shots - on_disk)}"
    )