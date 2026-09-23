"""
后台任务装饰器

将异步函数注册为后台任务。

用法：
    from backend.src.shared.core.tasks.decorators import background_task

    @background_task(max_retries=3, timeout=300)
    async def run_backtest(params: dict) -> dict:
        # 回测逻辑
        return {"return": 0.15}

    # 手动入队
    from backend.src.shared.core.tasks import task_queue
    task_id = await task_queue.enqueue(run_backtest, params={"strategy": "MA"})
"""

import functools
from collections.abc import Callable
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
T = TypeVar("T")


def background_task(
    *,
    max_retries: int = 0,
    timeout: float = 0,
) -> Callable[[Callable[P, T]], Callable[P, T]]:
    """后台任务装饰器。

    标记函数为可入队的后台任务，附加重试和超时配置。

    Args:
        max_retries: 最大重试次数（默认 0，不重试）
        timeout: 超时时间（秒，默认 0，无超时）

    Returns:
        装饰器函数
    """

    def decorator(func: Callable[P, T]) -> Callable[P, T]:
        func._background_task_config = {  # type: ignore[attr-defined]
            "max_retries": max_retries,
            "timeout": timeout,
        }

        @functools.wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            return await func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator
