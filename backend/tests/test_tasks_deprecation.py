"""C2：shared.core.tasks 弃用标记测试。

验证「先在 __init__ 加 DeprecationWarning」这一步已落地：
- 导入 shared.core.tasks 包即发出 DeprecationWarning
- 调用 lifespan 的 start/stop_task_workers 也发出 DeprecationWarning

注意：把进程内 asyncio 队列真实迁移到 jobs/ 需要随 JOB_BACKEND=db + migrations
灰度，不在本次批量改动范围；本测试只锁死「弃用信号已显式存在」这一中间里程碑。
"""

import asyncio
import importlib
import warnings

from backend.src.shared.core.tasks.task_runner import (
    start_task_workers,
    stop_task_workers,
)


def test_package_import_emits_deprecation():
    import backend.src.shared.core.tasks as tasks_pkg

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        importlib.reload(tasks_pkg)
    assert any(issubclass(w.category, DeprecationWarning) for w in caught), (
        "导入 shared.core.tasks 未发出 DeprecationWarning"
    )


def test_start_stop_task_workers_warn():
    class _FakeApp:
        state = type("S", (), {})()

    for fn in (start_task_workers, stop_task_workers):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                asyncio.run(fn(_FakeApp()))
            except Exception:
                # 告警之后若真正启动队列报错也无妨，本测试只关心弃用告警本身
                pass
        assert any(issubclass(w.category, DeprecationWarning) for w in caught), (
            f"{fn.__name__} 未发出 DeprecationWarning"
        )
