"""
后台任务模块（⚠️ 已弃用 / DEPRECATED）

.. deprecated::
    本模块（基于 asyncio.Queue 的 TaskQueue + TaskRunner）与 ``shared.core.jobs``
    职责重叠。架构决策（见优化清单 C2）：``jobs`` 是**唯一**的异步执行通道，
    本 ``tasks`` 模块进入退役流程。

迁移目标：``backend.src.shared.core.jobs``（持久化 job 队列表 + 原子认领 +
幂等键 + 自愈，跨进程/可重试）。

退役步骤（不破坏启动）：
1. ✅ 本 ``__init__`` 在导入即发出 ``DeprecationWarning``（已在导入链路上显式告警）。
2. ⏳ 调用点逐个迁到 ``jobs``（当前仅 ``bootstrap/lifespan.py`` 的
   ``start_task_workers`` / ``stop_task_workers`` 两处生产调用 + 个别测试桩）。
3. ⏳ 全迁完后再删除本模块（C2 验收：``grep -rn "shared.core.tasks"`` → 0）。

注意：第 2 步是把「进程内 asyncio 队列」换成「DB 持久化 job 消费」——执行模型变了，
必须随 ``JOB_BACKEND=db`` + migrations 一起灰度，不能静默替换。因此本步只做显式弃用标记，
真实迁移留作独立、受控的灰度，不在本次批量改动范围内。

历史用法（仅作迁移参考）：
    from backend.src.shared.core.tasks import task_queue, background_task

    @background_task(max_retries=3, timeout=300)
    async def run_backtest(params: dict) -> dict:
        return {"return": 0.15}

    task_id = await task_queue.enqueue(run_backtest, params={"strategy": "MA"})
    result = await task_queue.get_result(task_id)
"""

import warnings

# 导入即告警：任何 import backend.src.shared.core.tasks 的调用链都会收到，
# 让运维与开发者在启动/开发期就看到弃用信号。
warnings.warn(
    "shared.core.tasks 已弃用，请迁移到 shared.core.jobs（唯一异步执行通道）。"
    "详见 shared/core/tasks/__init__.py 的迁移说明。",
    DeprecationWarning,
    stacklevel=2,
)

__all__ = ["task_queue", "background_task", "start_task_workers", "stop_task_workers"]
