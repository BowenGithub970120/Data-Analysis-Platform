"""启动期配置校验（C12）：关键开关组合在进程启动前「响亮失败」，而非静默回落。

为什么需要它
────────────
``process_role`` / ``jobs/backend`` 的 ``resolve()`` 故意走「响亮降级」：
非法值打 ERROR 日志 + 计数 + 回落默认，但**不阻断启动**。这在运行期读开关时是
对的（避免一个 typo 让服务完全起不来）。

但「部署形态」层面的关键组合错误（例如用 ``api`` 入口却配 ``PROCESS_ROLE=scheduler``，
或 ``JOB_BACKEND=db`` 配 ``scheduler`` 入口导致 job 永远不被消费）应当**在进程启动前**
就被抓住并以非零状态退出，而不是带病运行几小时后才发现调度没跑。

因此本模块与 ``resolve()`` 分工：
- ``resolve()``：运行期读开关，非法值降级（保留）。
- ``validate_startup_config(entry)``：入口启动前调用，非法组合抛 ``ConfigValidationError``。

只覆盖两个有文档化语义的开关 + 与入口的匹配，不做额外的业务假设（如生产 Supabase 必填），
避免范围蔓延。
"""

from __future__ import annotations

from backend.src.shared.core.jobs.backend import (
    DB,
    MEMORY,
    VALID_BACKENDS,
    parse_backend,
    raw_backend,
)
from backend.src.shared.core.process_role import (
    ALL,
    API,
    SCHEDULER,
    VALID_ROLES,
    WORKER,
    parse_role,
    raw_role,
)

# 入口允许的 PROCESS_ROLE 集合。「all」是默认合并形态（uvicorn 开发入口），放行全部合法角色。
_ENTRY_ROLE_ALLOWED: dict[str, frozenset[str]] = {
    "api": frozenset({ALL, API}),
    "worker": frozenset({ALL, WORKER}),
    "scheduler": frozenset({ALL, SCHEDULER}),
    "all": VALID_ROLES,
}


class ConfigValidationError(Exception):
    """启动期配置非法：调用方应让进程以非零状态退出，而不是带病运行。"""


def validate_process_role(entry: str, *, _role: str | None = None) -> None:
    """校验 PROCESS_ROLE 取值合法，且与入口匹配。

    Args:
        entry: 入口标识（api / worker / scheduler / all）。
        _role: 可选，预先解析好的角色（测试注入用）；为 None 时从环境变量读取。
    """
    if _role is not None:
        resolved, valid = _role, _role in VALID_ROLES
        raw = _role
    else:
        raw = raw_role()
        resolved, valid = parse_role(raw)

    if not valid:
        raise ConfigValidationError(f"PROCESS_ROLE={raw!r} 非法：合法取值仅 {sorted(VALID_ROLES)}（未设 = {ALL}）。")

    allowed = _ENTRY_ROLE_ALLOWED.get(entry, VALID_ROLES)
    if resolved not in allowed:
        raise ConfigValidationError(
            f"PROCESS_ROLE={resolved!r} 与入口 {entry!r} 不匹配（入口 {entry!r} 允许的角色：{sorted(allowed)}）。"
        )


def validate_job_backend(entry: str) -> None:
    """校验 JOB_BACKEND 取值合法，且与入口不冲突。

    ``JOB_BACKEND=db`` 需要 job 消费循环来驱动，而 ``scheduler`` 入口不跑消费循环，
    该组合会导致 job 永远不被执行 —— 必须启动期拦下。
    """
    raw = raw_backend()
    backend, valid = parse_backend(raw)
    if not valid:
        raise ConfigValidationError(
            f"JOB_BACKEND={raw!r} 非法：合法取值仅 {sorted(VALID_BACKENDS)}（未设 = {MEMORY}）。"
        )
    if backend == DB and entry == "scheduler":
        raise ConfigValidationError(
            "JOB_BACKEND=db 与入口 scheduler 冲突：调度进程不执行 job 消费循环，"
            "job 将永远不被消费。请改用 api/worker 入口，或改回 JOB_BACKEND=memory。"
        )


def validate_startup_config(entry: str) -> None:
    """入口启动前统一校验入口：任何非法组合抛 ``ConfigValidationError``。

    Args:
        entry: 入口标识（api / worker / scheduler / all）。
    """
    validate_process_role(entry)
    validate_job_backend(entry)


# 便于测试与脚本直接引用进程角色常量
__all__ = [
    "ConfigValidationError",
    "validate_process_role",
    "validate_job_backend",
    "validate_startup_config",
    "ALL",
    "API",
    "SCHEDULER",
    "WORKER",
    "DB",
    "MEMORY",
]
