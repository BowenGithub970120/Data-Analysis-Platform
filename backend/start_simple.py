"""
简易启动脚本 - 用 uvicorn 启动 FastAPI 后端
用法: python backend/start_simple.py [port] [--verbose]
默认端口: 8002
默认静默模式（仅 warning+error，无 access log），加 --verbose 恢复全量日志
"""

import os
import sys

# 把项目根目录加入 sys.path，使 uvicorn 子进程能找到 backend 模块
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import uvicorn  # noqa: E402

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    port = int(args[0]) if args else 8002
    verbose = "--verbose" in flags

    # 静默模式：只显示 warning+error，不显示每个 HTTP 请求
    # 应用自身的 structured logging 不受影响（独立 logger）
    # 热重载：仅当 APP_ENV 显式设为 "development" 时启用
    # 默认关闭，避免代码修改导致程序意外终止
    reload = os.getenv("APP_ENV", "") == "development"

    # Windows TIME_WAIT 端口复用（Errno 10048 根治）
    import socket

    def _make_listen_socket(host: str, port: int) -> socket.socket:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, port))
        s.listen(128)
        return s

    listen_sock = _make_listen_socket("0.0.0.0", port)

    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=port,
        reload=reload,
        fd=listen_sock.fileno(),
        log_level="info" if verbose else "warning",
        access_log=verbose,
    )
