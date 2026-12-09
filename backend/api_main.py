"""API 进程入口（J01 三进程拆分 / ADR）。

用法（项目根目录）::

    python -m backend.api_main            # PROCESS_ROLE=api 语义：不启动进程内调度器
    python -m backend.api_main --port 8002

与现状的关系：
- ``python -m backend.api_main`` 且未设 PROCESS_ROLE → 角色解析为 all，
  行为与 ``python -m uvicorn backend.main:app`` **完全一致**（进程内调度器照起）。
- 配合拆分：``PROCESS_ROLE=api python -m backend.api_main`` +
  ``PROCESS_ROLE=scheduler python -m backend.scheduler_main`` 两个进程各自承担。

uvicorn 的 --reload 等开发参数请继续用 ``python -m uvicorn backend.main:app``，
本入口面向进程拆分后的部署形态。
"""

from __future__ import annotations

import argparse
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
    ap = argparse.ArgumentParser(description="API 进程入口（三进程拆分）")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8002)
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()

    import logging

    from backend.src.shared.core.config_validation import (
        ConfigValidationError,
        validate_startup_config,
    )
    from backend.src.shared.core.process_role import get_role, should_start_scheduler_in_api
    from backend.src.shared.core.structured_logging import configure_logging

    configure_logging()
    # C12：启动期校验关键开关组合，非法组合响亮失败（非零退出）而非静默回落
    try:
        validate_startup_config("api")
    except ConfigValidationError as exc:
        logging.getLogger(__name__).error("[ConfigValidation] %s", exc)
        return 2

    role = get_role()
    if not should_start_scheduler_in_api(role):
        logging.getLogger(__name__).info(
            "[ProcessRole] API 进程（无进程内调度器）。请确保 scheduler 进程在跑：python -m backend.scheduler_main"
        )

    import socket

    import uvicorn

    # Windows TIME_WAIT 端口复用（Errno 10048 根治）
    # 预创建带 SO_REUSEADDR 的监听 socket，让 uvicorn 接管 fd
    def _make_listen_socket(host: str, port: int) -> socket.socket:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, port))
        s.listen(128)
        return s

    listen_sock = _make_listen_socket(args.host, args.port)
    uvicorn.run(
        "backend.main:app",
        host=args.host,
        port=args.port,
        workers=args.workers,
        fd=listen_sock.fileno(),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
