"""E01a：两个共享线程执行器 —— api_executor（小）/ job_executor（大）。

## 问题

采集代码大量使用 ``asyncio.to_thread``（默认执行器，池上限 = min(32, cpu+4)）。
API 路径（Supabase 鉴权、字典加载等）与采集 job 共用**同一个默认池** ——
一次 fetch-all 的 50 个并发 to_thread 可以把默认池占满，让 API 请求排在采集后面。

## 方案

- ``api_executor``（小池）：API 请求路径的线程工作（独占，不被采集挤占）；
- ``job_executor``（大池）：采集/批量 job 的线程工作（可排队，不拖垮 API）。

``job_to_thread(fn, *args)`` 是 ``asyncio.to_thread`` 的**同签名替身**（用 job 池）；
E01b 已把 cattle_global 的全部 ``asyncio.to_thread`` 改到它上面 ——
语义唯一差异是"换了一个池"，单处回滚 = 还原该行。
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import functools
from collections.abc import Callable
from typing import Any

#: API 路径线程池（小）：鉴权/字典/配置类短任务
api_executor = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="api-worker")

#: 采集/批量 job 线程池（大）：cattle_global 的 to_thread 全部走这里
job_executor = concurrent.futures.ThreadPoolExecutor(max_workers=16, thread_name_prefix="job-worker")


async def job_to_thread(fn: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Any:
    """``asyncio.to_thread`` 的 job 池替身（同签名）。

    注：``to_thread`` 会透传 contextvars；run_in_executor 不会。采集代码不依赖
    contextvars（已在改造时逐一核对），若未来有依赖请在 fn 内显式传参。
    """
    if kwargs:
        fn = functools.partial(fn, **kwargs)
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(job_executor, fn, *args)


def shutdown_executors(wait: bool = False) -> None:
    """进程退出时调用（lifespan shutdown）；测试里 wait=False 快速丢弃。"""
    for ex in (api_executor, job_executor):
        ex.shutdown(wait=wait, cancel_futures=True)


__all__ = ["api_executor", "job_executor", "job_to_thread", "shutdown_executors"]
