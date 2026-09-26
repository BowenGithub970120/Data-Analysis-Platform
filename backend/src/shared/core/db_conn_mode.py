"""连接模型开关 ``DB_CONN_MODE``（**D01 造壳** / ADR-035）。

## 这个模块存在的唯一理由：把「回滚一天」变成「回滚一分钟」

ADR-035 的连接模型改造（D03 per-thread 读连接 + D04 全局单写者）是 **4 人日 🔴**：
必须在一次连续投入内做完，做到一半停下会留下「一半线程安全、一半不是」的连接层。
对于**投入时间不确定**的项目，🔴 不是靠攒够时间硬扛，而是先花 1 人日造壳 ——
把改造结果收敛到**一个环境变量**上：

    改造前：出问题 → 跨多文件 revert（天级，且 revert 本身要重新验证）
    改造后：出问题 → `DB_CONN_MODE=static` 重启（分钟级）

**本项目没有 git 远端**，没有「回滚到上一次发布的 tag」这条路，所以这个开关的价值比常规项目更高。

## 取值

| 值 | 含义 | 状态 |
|---|---|---|
| ``static``（**默认**） | 现状：SQLAlchemy ``StaticPool`` 全进程一条连接（``backend/src/db/engine.py``） | 已实现 |
| ``threaded`` | 目标：per-thread 读连接 + 全局单写者 | **未实现（D03/D04 才做）** |

## 三档语义（这是本模块的全部行为，别再加第四档）

1. **未设 / 空白 / ``static``** → ``static``，**零行为变化**。这是默认值永不改变的硬约束。
2. **``threaded``** → **合法但尚未实现**：降级回 ``static`` + **大声告警**（ERROR 日志，
   且经 ``/health`` 的 ``features.db_conn_mode`` 对外可见）。
   为什么不直接 ``NotImplementedError``？D01 的验收判据是「切 ``threaded`` 进程照起」——
   一个两个取值里有一个会让进程起不来的开关，在真实事故里**没人敢翻**，壳就白造了。
   降级 + 告警让它「安全但刺眼」，比「安全但静默」和「响亮但起不来」都好。
3. **非法值** → **fail-closed，导入/启动即失败**。

## 为什么非法值必须 fail-closed

把拼错的值（``Threaded``、``ture``、``1``）静默当成 ``static`` 会让开关**说谎**：
你以为自己翻了开关，实际上没有 —— 而这恰恰是回滚开关最不能有的性质。
所以这里是全模块**唯一**抛异常的地方，异常信息自带「合法取值」与「当前原始值」。

## D03/D04 落地时怎么改（唯一收口点）

把 ``threaded`` 加进 :data:`IMPLEMENTED_MODES`，然后在 ``engine.py`` 里按
``conn_mode()`` 分支建引擎。**不要**在这里加更多逻辑 —— 本模块只回答「用哪种模式」，
怎么建连接是 ``engine.py`` 的事。

## 与其它开关的关系

- ``STRICT_BOOT``（``bootstrap/router_registry.py``）：装配失败是否中止启动。
- ``SQLITE_INSTRUMENTATION``（``shared/core/sqlite_instrumentation.py``）：全局锁等待插桩的逃生口。
- 本开关只管**连接模型**，与 PRAGMA 无关（统一 PRAGMA 是 D02，独立任务、单独验证）。
"""

from __future__ import annotations

import logging
import os
from typing import Any, Final

logger = logging.getLogger(__name__)

#: 环境变量名（唯一真相点：除本模块外不得再直接读它）。
ENV_KEY: Final[str] = "DB_CONN_MODE"

#: 现状行为：StaticPool 全进程一条连接。
STATIC: Final[str] = "static"

#: ADR-035 目标：per-thread 读连接 + 全局单写者。
THREADED: Final[str] = "threaded"

VALID_MODES: Final[tuple[str, ...]] = (STATIC, THREADED)

#: 已**真正实现**的模式。
#: ⚠️ D03/D04 落地后把 THREADED 加进来 —— 这是全仓唯一需要改的收口点。
IMPLEMENTED_MODES: Final[tuple[str, ...]] = (STATIC,)

#: 默认值。**永不改变**：改它等于改变所有现网行为的默认语义。
DEFAULT_MODE: Final[str] = STATIC

_warned_unimplemented = False


class ConnModeError(RuntimeError):
    """``DB_CONN_MODE`` 取值非法（配置错误，必须让进程起来之前就炸）。"""


def raw_mode() -> str:
    """返回环境变量的原始值（已去首尾空白）；未设时返回空串。"""
    return os.environ.get(ENV_KEY, "").strip()


def requested_mode() -> str:
    """返回**请求**的连接模式（大小写不敏感），非法值抛 :class:`ConnModeError`。

    未设 / 空白 → :data:`DEFAULT_MODE`（``static``）。
    """
    raw = raw_mode()
    if not raw:
        return DEFAULT_MODE
    mode = raw.lower()
    if mode not in VALID_MODES:
        raise ConnModeError(
            f"{ENV_KEY} 取值非法：{raw!r}。合法取值：{' | '.join(VALID_MODES)}"
            f"（留空或删除该变量 = 默认 {DEFAULT_MODE}）。"
        )
    return mode


def is_implemented(mode: str) -> bool:
    """该模式是否已真正实现。"""
    return mode in IMPLEMENTED_MODES


def conn_mode() -> str:
    """返回**生效**的连接模式。

    - 请求值合法且已实现 → 原样返回。
    - 请求 ``threaded``（合法但未实现）→ 返回 ``static``（降级），并**告警一次**。
    - 请求值非法 → 抛 :class:`ConnModeError`（fail-closed，不降级）。

    启动期调用方（``engine.py``）应让它抛出去：配置错误就该在起来之前炸。
    健康检查等**不许失败**的调用方请改用 :func:`describe`。
    """
    mode = requested_mode()
    if mode == DEFAULT_MODE or is_implemented(mode):
        return mode
    _warn_unimplemented_once(mode)
    return DEFAULT_MODE


def _warn_unimplemented_once(mode: str) -> None:
    """``threaded`` 未实现的降级告警：**一次进程只喊一次**，但必须足够刺眼。"""
    global _warned_unimplemented
    if _warned_unimplemented:
        return
    _warned_unimplemented = True
    logger.error(
        "[DBConnMode] %s=%s 尚未实现（ADR-035 的 D03/D04），**已降级为 %s 继续运行**。"
        "这不是故障但不达预期：当前仍是 StaticPool 单连接 + 无 busy_timeout 的现状行为，"
        "并发写仍会在 5s 后抛 'database is locked'。",
        ENV_KEY,
        mode,
        DEFAULT_MODE,
    )


def describe() -> dict[str, Any]:
    """给 ``/health`` / ``/features`` 用的只读快照。**本函数永不抛异常**。

    健康检查是探针，任何配置错误都不该让它 500 —— 配置错要能**被看到**，而不是让探针死掉。
    """
    raw = raw_mode()
    info: dict[str, Any] = {
        "env": ENV_KEY,
        "requested": raw or DEFAULT_MODE,
        "effective": DEFAULT_MODE,
        "valid": True,
        "implemented": True,
        "default": DEFAULT_MODE,
        "valid_values": list(VALID_MODES),
        "implemented_values": list(IMPLEMENTED_MODES),
    }
    try:
        requested = requested_mode()
    except ConnModeError as exc:
        info["valid"] = False
        info["error"] = str(exc)
        info["implemented"] = False
        info["degraded"] = False
        return info

    info["requested"] = requested
    info["implemented"] = is_implemented(requested)
    info["effective"] = requested if is_implemented(requested) else DEFAULT_MODE
    info["degraded"] = requested != info["effective"]
    return info


def reset_warning_state() -> None:
    """仅供测试：清掉「已告警」标记。"""
    global _warned_unimplemented
    _warned_unimplemented = False


__all__ = [
    "DEFAULT_MODE",
    "ENV_KEY",
    "IMPLEMENTED_MODES",
    "STATIC",
    "THREADED",
    "VALID_MODES",
    "ConnModeError",
    "conn_mode",
    "describe",
    "is_implemented",
    "raw_mode",
    "requested_mode",
    "reset_warning_state",
]
