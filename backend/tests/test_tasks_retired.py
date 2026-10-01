"""C2 后续测试：shared.core.tasks 已退役，业务代码不得再引用。

验收标准（对齐清单 C2）：grep -rn "shared.core.tasks" backend/src → 0
（排除 tasks 包自身与 tests 目录；iam 的测试 stub 列表属于测试隔离，不算业务引用）。
"""

from __future__ import annotations

import pathlib

BACKEND_SRC = pathlib.Path(__file__).resolve().parents[1] / "src"


def test_no_business_refs_to_retired_tasks_package():
    hits: list[str] = []
    for p in BACKEND_SRC.rglob("*.py"):
        norm = str(p).replace("\\", "/")
        if "/shared/core/tasks/" in norm:  # 包自身的实现/自我引用，允许
            continue
        if "/tests/" in norm or p.name == "conftest.py":  # 测试目录（含 iam 的 stub 列表）
            continue
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            code = line.split("#", 1)[0]  # 去掉行内注释，避免退役说明误判
            if "shared.core.tasks" in code or "shared/core/tasks" in code:
                hits.append(norm)
                break
    assert hits == [], "业务代码仍引用已退役的 tasks 包（应只走 shared.core.jobs）：\n" + "\n".join(hits)


def test_lifespan_no_longer_starts_tasks_worker():
    """lifespan 不应再 import/启动 tasks 的 start_task_workers。"""
    lifespan = BACKEND_SRC / "bootstrap" / "lifespan.py"
    text = lifespan.read_text(encoding="utf-8", errors="ignore")
    assert "start_task_workers" not in text, "lifespan 仍启动已退役的 tasks worker"
    assert "stop_task_workers" not in text, "lifespan 仍停止已退役的 tasks worker"
