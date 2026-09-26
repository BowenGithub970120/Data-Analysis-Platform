"""调度进程入口（J01 三进程拆分 / ADR）。

用法（项目根目录）::

    python -m backend.scheduler_main

职责：把现在跑在 API 进程 lifespan 里的调度器（APSchedulerEngine + 内置任务 +
legacy 任务注册）**原样**搬到独立进程。注册内容与 lifespan 严格同源——都来自
``lifespan._register_legacy_tasks`` 与 ``register_builtin_tasks``，不另写一份
（两处各写一份会漂移，与 DDD 开关踩过的坑同款）。

配套：API 侧用 ``PROCESS_ROLE=api python -m backend.api_main`` 起服务。
未设 PROCESS_ROLE 时本进程照常可用（角色 all 也包含调度器语义）。
"""

from __future__ import annotations

import signal
import sys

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


def main() -> int:
    from backend.src.shared.core.structured_logging import configure_logging

    configure_logging()
    logger = __import__("logging").getLogger("backend.scheduler_main")

    from backend.src.bootstrap.db_init import init_all_databases
    from backend.src.bootstrap.lifespan import _register_legacy_tasks
    from backend.src.bootstrap.scheduler_engine import (
        APSchedulerEngine,
        register_builtin_tasks,
    )
    from backend.src.db.db_init import register_all_databases
    from backend.src.shared.core.logs import install_system_log_handler
    from backend.src.shared.core.process_role import get_role

    role = get_role()
    if role not in ("all", "scheduler"):
        logger.warning("[ProcessRole] 角色=%s 与调度入口不匹配（期望 all/scheduler），继续启动", role)

    # 与 API lifespan 相同的初始化顺序：DB → 日志 handler → 引擎 → 内置任务 → legacy 任务 → start
    init_all_databases()
    install_system_log_handler()
    register_all_databases()

    engine = APSchedulerEngine.get_instance()
    register_builtin_tasks(engine)
    _register_legacy_tasks(engine)
    engine.start()
    logger.info("[OK] 调度进程已启动（角色=%s）。Ctrl+C 停止。", role)

    stop = {"flag": False}

    def _handle(signum, _frame):
        logger.info("收到信号 %s，开始关闭调度器…", signum)
        stop["flag"] = True

    signal.signal(signal.SIGINT, _handle)
    signal.signal(signal.SIGTERM, _handle)
    # 同 worker_main：Windows 下以 CREATE_NEW_PROCESS_GROUP 起的进程收不到 CTRL+C，
    # 只有 CTRL+BREAK 能送达。缺这一行，运维脚本停调度进程只能硬杀。
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _handle)

    try:
        while not stop["flag"]:
            signal.pause()  # Unix-only；Windows 走下面的 AttributeError 兜底
    except AttributeError:  # Windows：signal.pause 不可用（3.13 仍无），用 sleep 轮询
        import time

        while not stop["flag"]:
            time.sleep(1)

    engine.shutdown(wait=True)
    logger.info("[OK] 调度进程已退出")
    return 0


if __name__ == "__main__":
    sys.exit(main())
