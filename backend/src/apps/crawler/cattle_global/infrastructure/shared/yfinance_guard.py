"""yfinance 全局互斥锁守护模块。

为什么需要互斥锁
----------------
yfinance 的 cookie jar（curl_cffi 持久化到 ``%LOCALAPPDATA%/py-yfinance/cookies.db``）
是**进程内单例、非线程安全**的。fetch-all 并行采集时，多个数据源会在各自的
``asyncio.to_thread`` 线程池线程里**并发**调用 yfinance，同时读写同一个 cookie
文件，导致 cookie/crumb 不匹配，进而**进程内后续所有 yfinance 调用全部失败**
（实测 grain_futures "11 rows error"，重启进程才恢复）。单源/双源串行都正常。

影响范围
--------
- ``b3_beef_stocks_adapter.py``（brazil 的 b3_beef_stocks）
- ``grain_futures_adapter.py``（grain_futures）

这两个源会在 fetch-all 并行时同时触发 yfinance 调用，因此必须共享同一把全局锁。

锁的粒度
--------
必须覆盖 ``yf.Ticker`` 构造 + ``ticker.history`` + ``ticker.info`` **整个调用链**，
因为 yfinance 在每一步都可能触发 cookie/crumb 刷新（构造 Ticker 时可能发请求解析
时区、history 一定发请求、info 一定发请求）。任何一步并发读写 cookie jar 都可能
破坏 cookie 状态，因此每次 yfinance 交互都要在锁内串行执行。

为什么用 threading.Lock 而非 asyncio.Lock
-----------------------------------------
yfinance 跑在 ``asyncio.to_thread`` 的线程池里（同步调用放到线程），不是跑在
事件循环线程上，所以必须用 ``threading.Lock`` 才能在不同线程之间互斥。
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any, TypeVar

T = TypeVar("T")

_YF_LOCK = threading.Lock()


def yf_call(fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """在全局互斥锁内执行 yfinance 调用，串行化 cookie jar 访问。

    用法示例（配合 asyncio.to_thread 使用）：:

        ticker = await asyncio.to_thread(yf_call, yf.Ticker, symbol)
        df = await asyncio.to_thread(
            yf_call, ticker.history, start=start_date, auto_adjust=False
        )
        ticker_info = await asyncio.to_thread(yf_call, lambda: ticker.info)

    Args:
        fn: 需要串行化的可调用对象（yfinance 相关调用）。
        *args, **kwargs: 透传给 fn 的位置/关键字参数。

    Returns:
        fn(*args, **kwargs) 的返回值。

    Note:
        仅对 yfinance 相关调用加锁；``requests`` 等线程安全的库**不需要**加锁。
    """
    with _YF_LOCK:
        return fn(*args, **kwargs)


def set_yfinance_proxy(proxy: str | None) -> None:
    """在锁内配置 yfinance 网络代理。

    yfinance 1.5.x 的代理通过全局配置 ``YfConfig.network.proxy`` 设置
    （见 yfinance/config.py 的 ConfigMgr）。``YfData._set_session`` 在创建会话时
    读取该值并写入 ``session.proxies``，因此必须在创建 Ticker 之前设置。
    旧版 ``YfData(proxy=...)`` 在 1.5.x 已移除（会抛 TypeError），勿再使用。
    配置对象是进程内全局单例，写入必须与其它 yfinance 调用串行化，
    避免 fetch-all 并行时配置写入与请求并发。调用方应通过
    ``await asyncio.to_thread(yf_call, set_yfinance_proxy, proxy)`` 使用。

    Args:
        proxy: 代理 URL（如 ``http://127.0.0.1:17891``），None 表示直连。
    """
    from yfinance.config import YfConfig

    YfConfig.network.proxy = proxy
