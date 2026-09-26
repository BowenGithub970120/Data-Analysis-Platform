"""Worker 进程入口（J01 三进程拆分 / ADR）—— **壳**，消费者由 J02/J03 填充。

用法（项目根目录）::

    python -m backend.worker_main

当前状态（J01 造壳）：进程可启动、可优雅退出、带心跳日志 —— 证明"独立 worker 进程"
这条运行路径存在且可用。job 表（J02）、幂等键（J02b）、真正的消费者循环（J03，
与进程内执行并存并用开关切换）在此之上逐层填充。

**现在这个进程不做任何业务工作** —— 不是坏了，是还没到那一步（J02/J03）。
"""

from __future__ import annotations

import signal
import sys
import time

sys.dont_write_bytecode = True

import os  # noqa: E402

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND = os.path.dirname(os.path.abspath(__file__))
for _p in (_ROOT, _BACKEND):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(_BACKEND, ".env.local"), override=True)
    load_dotenv(os.path.join(_BACKEND, ".env"), override=False)
    load_dotenv(os.path.join(_ROOT, ".env.local"), override=True)
    load_dotenv(os.path.join(_ROOT, ".env"), override=False)
except ImportError:  # pragma: no cover
    import warnings

    warnings.warn("python-dotenv 未安装，无法加载 .env 文件")

HEARTBEAT_SECONDS = 30


def main() -> int:
    from backend.src.shared.core.structured_logging import configure_logging

    configure_logging()
    logger = __import__("logging").getLogger("backend.worker_main")

    from backend.src.shared.core.jobs import consumer
    from backend.src.shared.core.jobs.backend import DB, get_backend
    from backend.src.shared.core.jobs.handlers_builtin import register_builtin_handlers
    from backend.src.shared.core.process_role import get_role

    role = get_role()
    if role not in ("all", "worker"):
        logger.warning("[ProcessRole] 角色=%s 与 worker 入口不匹配（期望 all/worker），继续启动", role)

    backend = get_backend()
    if backend != DB:
        logger.warning(
            "[Worker] JOB_BACKEND=memory：worker 消费循环只在 JOB_BACKEND=db 时启动（J03 语义），当前以心跳壳模式空转。"
        )

    register_builtin_handlers()

    stop = {"flag": False}

    def _handle(signum, _frame):
        logger.info("收到信号 %s，worker 开始退出…", signum)
        stop["flag"] = True

    signal.signal(signal.SIGINT, _handle)
    signal.signal(signal.SIGTERM, _handle)

    if backend == DB:
        # J03：真正的消费循环（原子认领 → 执行 → 完成/重试），SIGINT/SIGTERM 优雅退出
        import threading

        stop_event = threading.Event()

        def _watch():
            while not stop["flag"]:
                time.sleep(0.2)
            stop_event.set()

        threading.Thread(target=_watch, name="signal-watch", daemon=True).start()
        consumer.run_consumer_loop("worker-main", stop_event=stop_event)
        logger.info("[OK] worker 进程已退出")
        return 0

    # 造壳模式：进程照起、心跳、优雅退出（JOB_BACKEND 未切到 db 时的默认形态）
    logger.warning(
        "[Worker] 造壳模式：job 消费需 JOB_BACKEND=db 才启用，当前进程空转（心跳 %ds）。",
        HEARTBEAT_SECONDS,
    )
    beats = 0
    while not stop["flag"]:
        time.sleep(HEARTBEAT_SECONDS)
        if not stop["flag"]:
            beats += 1
            logger.info("[Worker] heartbeat #%d（壳，无业务工作）", beats)

    logger.info("[OK] worker 进程已退出（心跳 %d 次）", beats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
