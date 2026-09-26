"""job 消费者循环（J03）：认领 → 执行 → 完成/重试，供任意进程复用。

**同一个循环、两种宿主**：
- ``python -m backend.worker_main``（PROCESS_ROLE=worker）—— 独立 worker 进程；
- API 进程内后台线程（``JOB_BACKEND=db`` 且进程角色含 API 时，由 lifespan 启动）。

因为 ``claim_next`` 是原子认领，两种宿主**同时跑也不会双执行**（J03 中间态安全）。

handler 注册表是显式的：``register_handler(job_type, fn)``。没有注册的 job_type
认领到后**立即 fail（不重试）**并 ERROR —— 静默吞掉一个没人会的任务是最坏的漏报。
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
import threading
import time
from collections.abc import Callable
from typing import Any

from backend.src.shared.core.jobs import store

logger = logging.getLogger(__name__)

Handler = Callable[[dict], Any]

_HANDLERS: dict[str, Handler] = {}
_registry_lock = threading.Lock()


def register_handler(job_type: str, fn: Handler) -> None:
    """注册 job_type → 处理函数（幂等：重复注册后者覆盖，记 WARNING）。"""
    with _registry_lock:
        if job_type in _HANDLERS:
            logger.warning("[JobConsumer] job_type %r 重复注册，后者覆盖", job_type)
        _HANDLERS[job_type] = fn


def known_handlers() -> list[str]:
    return sorted(_HANDLERS)


async def run_handler_async(job_type: str, payload: dict) -> Any:
    """memory 后端的执行通道：同一 handler 注册表，进程内即发即弃。

    未注册类型 → ERROR + 不执行（与 db 后端的"未注册即 failed 不重试"同语义）。
    """
    handler = _HANDLERS.get(job_type)
    if handler is None:
        logger.error("[JobConsumer] memory 模式收到未注册的 job_type=%r —— 不执行", job_type)
        return None
    try:
        result = handler(payload)
        if asyncio.iscoroutine(result):
            result = await result
        return result
    except Exception as exc:  # noqa: BLE001
        logger.error("[JobConsumer] memory 执行 job_type=%s 失败：%s", job_type, exc)
        return None


def run_once(worker_id: str, *, db_path: Any = None) -> bool:
    """认领并执行一条任务。返回是否执行了任务（供调用方决定是否继续轮询）。

    契约（每条都有测试）：
    - 认领到已注册类型 → 执行 → finish（result=str(retval)）；
    - handler 抛异常 → fail（可重试则放回 pending，次数用尽置 failed）；
    - 认领到未注册类型 → 不重试直接 failed + ERROR（绝不静默）。

    ``db_path`` 仅测试用（默认 = 生产 scheduler.db）。
    """
    job = store.claim_next(worker_id, db_path=db_path)
    if job is None:
        return False
    handler = _HANDLERS.get(job.job_type)
    if handler is None:
        msg = f"没有 job_type={job.job_type!r} 的 handler —— 任务置 failed（不重试）"
        logger.error("[JobConsumer] %s（job_id=%s）", msg, job.id)
        store.fail(job.id, msg, retry=False, db_path=db_path)
        return True
    try:
        result = handler(job.payload)
        store.finish(job.id, result=str(result) if result is not None else "", db_path=db_path)
        return True
    except Exception as exc:  # noqa: BLE001 - handler 异常必须变成任务失败而不是进程崩溃
        will_retry = store.fail(job.id, f"{type(exc).__name__}: {exc}", db_path=db_path)
        logger.error(
            "[JobConsumer] job_id=%s type=%s 第 %s/%s 次失败：%s%s",
            job.id,
            job.job_type,
            job.attempts,
            job.max_attempts,
            exc,
            "（放回 pending 重试）" if will_retry else "（已置 failed）",
        )
        return True


def run_consumer_loop(
    worker_id: str,
    *,
    stop_event: threading.Event | None = None,
    poll_interval: float = 2.0,
    idle_sleep: float = 1.0,
    recover_stale_every: int = 30,
    db_path: Any = None,
) -> None:
    """阻塞式消费循环（认领空转时休眠；定期做 stale 恢复）。

    ``stop_event`` 置位后退出（worker_main 用它响应 SIGINT/SIGTERM）。
    """
    logger.info(
        "[JobConsumer] 消费循环启动（worker=%s，已注册 handler：%s）", worker_id, ", ".join(known_handlers()) or "无"
    )
    iterations = 0
    while not (stop_event is not None and stop_event.is_set()):
        iterations += 1
        if iterations % recover_stale_every == 1:
            try:
                recovered = store.recover_stale(db_path=db_path)
                if recovered:
                    logger.warning("[JobConsumer] 恢复 %d 条 stale claimed 任务", recovered)
            except Exception as exc:  # noqa: BLE001 - 恢复失败不得终止循环
                logger.error("[JobConsumer] stale 恢复失败：%s", exc)
        try:
            worked = run_once(worker_id, db_path=db_path)
        except store.JobsError as exc:
            logger.error("[JobConsumer] job 表不可用：%s（%ss 后重试）", exc, poll_interval)
            time.sleep(poll_interval)
            continue
        except sqlite3.Error as exc:
            # 三进程同抢同一个 scheduler.db 时，``BEGIN IMMEDIATE`` 在 busy_timeout（30s）内
            # 拿不到写锁会抛 ``sqlite3.OperationalError: database is locked``。它**不是**
            # JobsError 的子类 —— 不兜住就会穿透本循环、穿透 ``worker_main.main()``，
            # **整个 worker 进程崩掉**（已用 j05_lock_contention_probe.py 复现：持锁 66.5s 后
            # worker 进程 exit 1）。锁竞争是并发下的正常现象，不是致命错误 —— 退避后继续。
            logger.error(
                "[JobConsumer] SQLite 错误（锁竞争/库忙）：%s: %s（%ss 后退避重试，循环继续）",
                type(exc).__name__,
                exc,
                poll_interval,
            )
            time.sleep(poll_interval)
            continue
        if not worked and stop_event is not None:
            stop_event.wait(idle_sleep)
        elif not worked:
            time.sleep(idle_sleep)
    logger.info("[JobConsumer] 消费循环退出（worker=%s）", worker_id)


def start_background_consumer(worker_id: str) -> threading.Event:
    """API 进程内消费：起一个 daemon 线程跑同一循环，返回 stop event（shutdown 时置位）。"""
    stop_event = threading.Event()
    t = threading.Thread(
        target=run_consumer_loop,
        args=(worker_id,),
        kwargs={"stop_event": stop_event},
        name="job-consumer",
        daemon=True,
    )
    t.start()
    return stop_event
