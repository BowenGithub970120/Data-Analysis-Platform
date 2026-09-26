"""JOB_BACKEND 开关（J03）：job 走进程内队列（现状）还是 worker_jobs 表。

## 取值（语义与 process_role/db_conn_mode 同构：大小写敏感、None≠""、非法响亮降级）

| 值 | 含义 |
|---|---|
| 未设（``None``） | 合法默认 = ``memory``：``submit_job`` 走进程内 asyncio 队列（**与现状逐行等价**） |
| ``memory`` | 同上 |
| ``db`` | ``submit_job`` 写 ``worker_jobs`` 表；消费由认领语义保证**恰好一次** |
| 其他一切（含 ``""`` 显式设空） | **非法**：ERROR + 计数 + 回落 ``memory``，不阻断 |

## 为什么 db 模式天然没有「重复执行」问题（J03 最大的坑）

roadmap §⑤ 警告的中间态危害是"任务一半走进程内、一半走 worker → 同一任务执行两次"。
本设计的认领（``store.claim_next``）在单个 ``BEGIN IMMEDIATE`` 事务里完成
SELECT+UPDATE —— SQLite 单写者锁保证**任意拓扑下每个任务恰好被一个消费者执行**：
API 进程内消费者和 worker 进程同时跑也只是"谁先抢到谁做"，不是双执行。
所以开关选择的是**任务放哪**，而不是"允不允许跑两份消费者"。
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

ENV_KEY = "JOB_BACKEND"

MEMORY = "memory"
DB = "db"
VALID_BACKENDS = frozenset({MEMORY, DB})
DEFAULT_BACKEND = MEMORY

_frozen: str | None = None
_resolved = False


def parse_backend(raw: str | None) -> tuple[str, bool]:
    """纯函数：None → (memory, True)；精确 token → 合法；其余 → (memory, False)。"""
    if raw is None:
        return DEFAULT_BACKEND, True
    if raw in VALID_BACKENDS:
        return raw, True
    return DEFAULT_BACKEND, False


def raw_backend() -> str | None:
    import os

    return os.environ.get(ENV_KEY)


def resolve() -> str:
    """启动期解析一次并冻结；非法值响亮降级。"""
    global _frozen, _resolved
    if _resolved:
        return _frozen or DEFAULT_BACKEND

    raw = raw_backend()
    backend, valid = parse_backend(raw)
    if not valid:
        logger.error(
            "[JobBackend] %s 取值非法：%r —— 合法取值只有 %s（未设 = %s）。已回落 %s。",
            ENV_KEY,
            raw,
            " | ".join(sorted(VALID_BACKENDS)),
            DEFAULT_BACKEND,
            DEFAULT_BACKEND,
        )
        try:
            from backend.src.shared.core.metrics import PROCESS_ROLE_INVALID_TOTAL

            PROCESS_ROLE_INVALID_TOTAL.labels(reason="unknown_token").inc()
        except Exception:  # pragma: no cover
            logger.debug("[JobBackend] 指标发布失败", exc_info=False)
    _frozen = backend
    _resolved = True
    logger.info("[JobBackend] 生效后端=%s（原始值=%r）", backend, raw)
    return backend


def get_backend() -> str:
    return resolve()


def describe() -> dict:
    raw = raw_backend()
    return {
        "env": ENV_KEY,
        "raw": raw,
        "valid": parse_backend(raw)[1],
        "backend": _frozen or DEFAULT_BACKEND,
        "resolved": _resolved,
    }


def reset_state_for_tests() -> None:
    global _frozen, _resolved
    _frozen = None
    _resolved = False
