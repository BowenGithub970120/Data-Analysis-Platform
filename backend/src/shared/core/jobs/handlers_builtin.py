"""内置 job handler（J03）：目前只有 ``ping`` 自检任务。

真实的采集/量化 handler 由后续批次逐个注册（J03+ 接线）——
注册点集中在这里，避免散落各处造成"哪些任务能被 worker 跑"无法盘点。
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.src.shared.core.jobs.consumer import register_handler


def _ping(payload: dict) -> str:
    """自检任务：回显 payload 并返回时间戳（对拍验收用）。"""
    return f"pong {payload} @ {datetime.now(timezone.utc).isoformat(timespec='seconds')}"


def register_builtin_handlers() -> None:
    register_handler("ping", _ping)
