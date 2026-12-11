"""
简易启动脚本 - 用 uvicorn 启动 FastAPI 后端
用法: python backend/start_simple.py [port] [--verbose]
默认端口: 8002
默认静默模式（仅 warning+error，无 access log），加 --verbose 恢复全量日志
"""

import errno
import os
import socket
import sys
import time

# 把项目根目录加入 sys.path，使 uvicorn 子进程能找到 backend 模块
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import uvicorn  # noqa: E402

# Windows TIME_WAIT 防御：
# kill-ports.cjs 先 taskkill 杀老进程，然后最多 30s 轮询端口释放。
# 但它的 TCP connect() 探测对 TIME_WAIT 状态可能误判为 ECONNREFUSED -> "可用了"，
# 随后 uvicorn 内部再 bind 报 Errno 10048；而且 uvicorn 把这个错误 sys.exit(1)
# 不 raise，外面 try/except 抓不到。
# 解法：进 uvicorn.run() 之前用普通 socket 做一次 bind 探测（raise 出 OSError），
# 捕获后 sleep 重试。累计等待 62s 足以覆盖 Windows TIME_WAIT 默认 30~120s。
# 注意不使用 SO_REUSEADDR —— Windows 对 TIME_WAIT 状态不允许 SO_REUSEADDR 抢占，
# 那会直接抛 PermissionError (WinError 10013 / errno=13)。
_PORT_BUSY_ERRNOS = {
    errno.EADDRINUSE,  # Linux
    errno.EACCES,  # Windows Python 3.10+ 把 10013 映射成 errno=13
    13,  # WinError 10013 映射（保险）
    10048,  # WinError 10048 TIME_WAIT
}
_RETRY_INTERVALS = [2, 4, 8, 16, 32]  # 累计 62s, 覆盖 Windows TIME_WAIT


def _probe_port_bind(host: str, port: int) -> None:
    """探测能否 bind 指定端口，失败抛 OSError。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((host, port))
    finally:
        s.close()


def _run_with_retry(host: str, port: int, **uvicorn_kwargs) -> None:
    """bind 探测失败时指数退避重试，成功后启动 uvicorn。"""
    for attempt, wait in enumerate(_RETRY_INTERVALS, start=1):
        try:
            _probe_port_bind(host, port)
            break
        except OSError as exc:
            if exc.errno not in _PORT_BUSY_ERRNOS or attempt >= len(_RETRY_INTERVALS):
                raise
            print(
                f"[start_simple] 端口 {port} 仍在 TIME_WAIT（Errno {exc.errno}），"
                f"{wait}s 后第 {attempt}/{len(_RETRY_INTERVALS)} 次重试..."
            )
            time.sleep(wait)

    uvicorn.run(host=host, port=port, **uvicorn_kwargs)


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
    _run_with_retry(
        host="0.0.0.0",
        port=port,
        app="backend.main:app",
        reload=reload,
        log_level="info" if verbose else "warning",
        access_log=verbose,
    )
