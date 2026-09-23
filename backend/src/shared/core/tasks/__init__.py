"""
后台任务模块

提供基于 asyncio 的后台任务队列，用于异步执行耗时操作（回测、爬虫、报告生成等）。

核心组件：
- TaskQueue: 任务队列（基于 asyncio.Queue）
- TaskRunner: Worker 消费循环（lifespan 管理）
- @background_task: 装饰器（将函数注册为后台任务）
- Task / TaskStatus / TaskResult: 任务数据模型

设计原则：
- 进程内 asyncio.Queue（适合模块化单体）
- 接口兼容 Celery/ARQ 迁移
- 失败自动重试 + 超时控制
- Prometheus 指标集成
- 事件总线集成（任务完成/失败自动发事件）

用法：
    from backend.src.shared.core.tasks import task_queue, background_task

    @background_task(max_retries=3, timeout=300)
    async def run_backtest(params: dict) -> dict:
        # 回测逻辑
        return {"return": 0.15}

    # 入队
    task_id = await task_queue.enqueue(run_backtest, params={"strategy": "MA"})

    # 查询结果
    result = await task_queue.get_result(task_id)
"""
