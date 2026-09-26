"""PROCESS_ROLE 进程角色开关（J01 造壳 / 三进程拆分 ADR）。

## 为什么要有这个开关

三进程拆分（API / scheduler / worker）是 3.5🟡 + 0.5🔴 的多日改造。J01 先造壳：
把"这个进程该启动哪些部件"收敛到**一个环境变量**上，使拆分变成「改 env 起不同入口」，
合并运行（现状）与拆分运行共用同一套代码路径。

## 取值（语义与 db_conn_mode 的 MUST-01 裁定同构：大小写敏感、区分未设与设空）

| 值 | 含义 |
|---|---|
| 未设（``None``） | 合法默认 = ``all``（API + 进程内调度器，**与现状逐行等价**），静默 |
| ``all`` | 同上 |
| ``api`` | API 进程：lifespan 跳过调度器启动（scheduler 由独立进程承担） |
| ``scheduler`` | 调度进程：由 ``backend.scheduler_main`` 入口承担，API 进程不该用 |
| ``worker`` | worker 进程：由 ``backend.worker_main`` 入口承担（J02/J03 填充消费者） |
| 其他一切（含 ``""`` 显式设空 / ``API`` / ``All`` / 拼错） | **非法**：ERROR 日志 + 计数 + 回落 ``all`` 继续启动（响亮降级，不静默、不阻断） |

## 解析时机：启动期一次，然后冻结

``resolve()`` 读一次并冻结；``get_role()`` 返回冻结值。运行中改 env 不影响生效角色。
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

ENV_KEY = "PROCESS_ROLE"

ALL = "all"
API = "api"
SCHEDULER = "scheduler"
WORKER = "worker"
VALID_ROLES = frozenset({ALL, API, SCHEDULER, WORKER})
DEFAULT_ROLE = ALL

_frozen_role: str | None = None
_resolved = False


def parse_role(raw: str | None) -> tuple[str, bool]:
    """纯函数：原始值 → ``(role, valid)``（不读环境变量）。

    - ``None``（未设）→ ``(all, True)`` —— 合法默认，静默
    - 精确小写 token（all/api/scheduler/worker）→ ``(该值, True)``
    - 其余一切（含 ``""`` 显式设空、大小写变体）→ ``(all, False)``
    """
    if raw is None:
        return DEFAULT_ROLE, True
    if raw in VALID_ROLES:
        return raw, True
    return DEFAULT_ROLE, False


def raw_role() -> str | None:
    """环境变量原始值；未设返回 ``None``（保留「未设 ≠ 设空」的区分）。"""
    return os.environ.get(ENV_KEY)


def resolve() -> str:
    """启动期解析一次并冻结。非法值响亮降级（ERROR + 指标），不阻断启动。"""
    global _frozen_role, _resolved
    if _resolved:
        return _frozen_role or DEFAULT_ROLE

    raw = raw_role()
    role, valid = parse_role(raw)

    if not valid:
        logger.error(
            "[ProcessRole] %s 取值非法：%r —— 合法取值只有 %s（未设 = %s）。"
            "已回落 %s 继续启动，但这是配置错误：你以为拆分了角色而实际上没有。",
            ENV_KEY,
            raw,
            " | ".join(sorted(VALID_ROLES)),
            DEFAULT_ROLE,
            DEFAULT_ROLE,
        )
        try:
            from backend.src.shared.core.metrics import record_process_role

            record_process_role(role=DEFAULT_ROLE, source="env", invalid=True)
        except Exception:  # pragma: no cover - 指标不可用不得影响启动
            logger.debug("[ProcessRole] 指标发布失败", exc_info=False)
    else:
        try:
            from backend.src.shared.core.metrics import record_process_role

            record_process_role(role=role, source="default" if raw is None else "env", invalid=False)
        except Exception:  # pragma: no cover
            logger.debug("[ProcessRole] 指标发布失败", exc_info=False)

    _frozen_role = role
    _resolved = True
    logger.info("[ProcessRole] 生效角色=%s（原始值=%r）", role, raw)
    return role


def get_role() -> str:
    """返回冻结后的生效角色（未 resolve 时自动 resolve）。"""
    return resolve()


def should_start_scheduler_in_api(role: str | None = None) -> bool:
    """API 进程内是否启动调度器：仅 ``all``（现状）。``api`` 角色由独立调度进程承担。"""
    return (role or get_role()) == ALL


def describe() -> dict:
    """/health 可读的当前状态（冻结值）。"""
    raw = raw_role()
    valid = parse_role(raw)[1]
    return {
        "env": ENV_KEY,
        "raw": raw,
        "valid": valid,
        "role": _frozen_role or DEFAULT_ROLE,
        "resolved": _resolved,
    }


def reset_state_for_tests() -> None:
    """仅供测试：清冻结状态。"""
    global _frozen_role, _resolved
    _frozen_role = None
    _resolved = False
