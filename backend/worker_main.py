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

    from backend.src.shared.core.config_validation import (
        ConfigValidationError,
        validate_startup_config,
    )

    # C12：启动期校验关键开关组合，非法组合响亮失败（非零退出）而非静默回落
    try:
        validate_startup_config("worker")
    except ConfigValidationError as exc:
        logger.error("[ConfigValidation] %s", exc)
        return 2

    from backend.src.shared.core.jobs import consumer
    from backend.src.shared.core.jobs.backend import DB, get_backend
    from backend.src.shared.core.jobs.handlers_builtin import register_builtin_handlers

    backend = get_backend()
    if backend != DB:
        logger.warning(
            "[Worker] JOB_BACKEND=memory：worker 消费循环只在 JOB_BACKEND=db 时启动（J03 语义），当前以心跳壳模式空转。"
        )

    register_builtin_handlers()

    # worker 身份：三进程形态下必须能从 worker_jobs.claimed_by 反查「是哪个进程干的」。
    # 与 API 侧（bootstrap/lifespan.py 用 f"api-{pid}"）同构：WORKER_ID 显式指定优先，
    # 否则退化成 worker-main-<pid>（同机起多个 worker 时仍可区分）。
    worker_id = os.environ.get("WORKER_ID", "").strip() or f"worker-main-{os.getpid()}"

    stop = {"flag": False}

    def _handle(signum, _frame):
        logger.info("收到信号 %s，worker 开始退出…", signum)
        stop["flag"] = True

    signal.signal(signal.SIGINT, _handle)
    signal.signal(signal.SIGTERM, _handle)
    # Windows：以 CREATE_NEW_PROCESS_GROUP 起的进程**收不到 CTRL+C**（该标志会禁用进程组的
    # CTRL+C），只剩 CTRL+BREAK 可用。没有这一行，脚本/计划任务场景要停 worker 只能
    # TerminateProcess 硬杀 —— 会留下 claimed 未完成的作业，要等 10 分钟 recover_stale 才自愈。
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _handle)

    if backend == DB:
        # J03：真正的消费循环（原子认领 → 执行 → 完成/重试），SIGINT/SIGTERM 优雅退出
        import threading

        stop_event = threading.Event()

        def _watch():
            while not stop["flag"]:
                time.sleep(0.2)
            stop_event.set()

        threading.Thread(target=_watch, name="signal-watch", daemon=True).start()

        # ── 启动自愈（P0-2）──────────────────────────────────────────────────
        # Windows 上 SIGTERM 处理器实测不触发，计划任务/脚本停 worker 只能 TerminateProcess
        # 硬杀 —— 被杀那一刻认领到的作业会留在 claimed。而 recover_stale 的唯一调用点在
        # 消费循环**内部**（consumer.run_consumer_loop），进程已经死了，那段代码根本没机会跑：
        # 下一个 worker 起来时要等到**循环第一轮**才捞，且那一轮若撞上锁竞争会先崩在
        # claim_next（P0-1 的成因）—— 实测修复前这条作业就永久卡在 claimed（报告 §6.2）。
        # 所以在进入循环**之前**先捞一次，并用 try 兜住：自愈失败不得变成启动失败。
        try:
            from backend.src.shared.core.jobs import store

            _recovered = store.recover_stale()
            logger.info("[Worker] 启动自愈：恢复 %d 条超期 claimed 作业", _recovered)
        except Exception as _rec_exc:  # noqa: BLE001 - 自愈失败不得阻断启动
            logger.error(
                "[Worker] 启动自愈失败（不阻断启动，进入循环后会重试）：%s: %s",
                type(_rec_exc).__name__,
                _rec_exc,
            )

        logger.info("[Worker] 消费循环启动中（worker_id=%s）", worker_id)
        consumer.run_consumer_loop(worker_id, stop_event=stop_event)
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
