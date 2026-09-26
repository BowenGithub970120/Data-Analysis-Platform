"""连接模型开关 ``DB_CONN_MODE``（**D01 造壳** / ADR-035）。

## 这个模块存在的唯一理由：把「回滚一天」变成「回滚一分钟」

ADR-035 的连接模型改造（D03 per-thread 读连接 + D04 全局单写者）是 **4 人日 🔴**：
必须在一次连续投入内做完，做到一半停下会留下「一半线程安全、一半不是」的连接层。
对于**投入时间不确定**的项目，🔴 不是靠攒够时间硬扛，而是先花 1 人日造壳 ——
把改造结果收敛到**一个环境变量**上：

    改造前：出问题 → 跨多文件 revert（天级，且 revert 本身要重新验证）
    改造后：出问题 → `DB_CONN_MODE=static` 重启（分钟级）

**本项目没有 git 远端**，没有「回滚到上一次发布的 tag」这条路，所以这个开关的价值比常规项目更高。

## 取值与三档语义（MUST-01 / MUST-03 / MUST-04）

| 值 | 含义 | 状态 |
|---|---|---|
| ``static``（**默认**） | 现状：SQLAlchemy ``StaticPool`` 全进程一条连接（``backend/src/db/engine.py``） | 已实现 |
| ``threaded`` | 目标：per-thread 读连接 + 全局单写者 | **已实现（D03/D04，见 ``shared/core/connection_router.py``）** |

1. **未设 / 空白 / ``static``** → ``static``，**零行为变化**（默认值永不改变）。
2. **``threaded``** → 合法但**未实现**：生效仍为 ``static``，但必须**响亮**——
   ERROR 日志 + ``db_conn_mode_degraded`` 指标 + ``/health`` 可见。
   为什么不直接 ``NotImplementedError``：D01 的验收判据是「切 ``threaded`` 进程照起」。
   一个两个取值里有一个会让进程起不来的开关，在真实事故里**没人敢翻**，壳就白造了。
3. **非法值**（拼错、``1``、``true``、``on``、``Threaded mode`` 等一切非精确 token）→
   **响亮降级**：ERROR 日志（含原始值）+ ``db_conn_mode_invalid_total{reason="unknown_token"}``
   + ``/health`` 里 ``valid=false``，生效模式回落 ``static``，**不中止启动**。

   > 为什么是「响亮降级」而不是「fail-closed 中止启动」：本项目已有成例
   > （``STRICT_BOOT`` / ``EVENTBUS_STRICT`` 默认都不阻断启动），且本机没有 CI、
   > 没有远端，一个 ``.env`` 拼错就让服务起不来，代价远大于收益。
   > 关键是**不能静默** —— 静默降级会让开关说谎（你以为翻了开关，其实没有），
   > 而这里有三处信号（ERROR 日志 / 指标 / health 字段）同时说"你写错了"。

### 取值口径（**刻意比 ``ddd_mode_enabled()`` 更严**，依安全审计 §8.1 裁定）

    raw is None         → ("static", True)    ← 未设置：合法默认，不报错
    raw == "static"     → ("static", True)
    raw == "threaded"   → ("threaded", True)
    其余一切             → ("static", False)   ← 含 ""（显式设空）、"  "、"Static"、"STATIC"、
                                                 "Threaded"、" threaded "、"1"/"true"/"yes"/"on"

- **大小写敏感**：不做 case-fold。`Static` 是**非法**（ERROR + 回落 static）。
- **不 trim**：`" static "` 是**非法**。「精确 token」比「聪明地容错」更适合一个回滚开关 ——
  取值只有两种写法，没有第二种解释。
- **未设 vs 设空是有意义地区分的**：`os.getenv` 对「未设」返回 ``None``、对 ``X=`` 返回 ``""``；
  前者是正常默认，后者是**配置事故**（想设但设空了），必须报错。
- **严禁任何 truthy 强转、严禁别名**（`1`/`true`/`yes`/`on` 一律非法）。

## 解析时机（MUST-05）：启动期一次，然后冻结

``resolve()`` 在启动期读一次环境变量并**冻结**；之后 ``get_conn_mode()`` 返回冻结值。
**不得**每次请求重新读 —— 运行中被改的 env 会让"我到底跑在哪个模式"变成薛定谔。

## 与其它开关的关系

- ``STRICT_BOOT``（``bootstrap/router_registry.py``）：装配失败是否中止启动。
- ``SQLITE_INSTRUMENTATION``（``shared/core/sqlite_instrumentation.py``）：全局锁等待插桩的逃生口。
- 本开关只管**连接模型**，与 PRAGMA 无关（统一 PRAGMA 是 D02，已于
  ``shared/core/sqlite_pragmas.py`` 落地，与 ``DB_CONN_MODE`` 正交、独立逃生口
  ``SQLITE_PRAGMA=0``，MUST-07）。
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
#: ⚠️ D03/D04 落地后（2026-09-27）THREADED 已加入 —— 这是全仓唯一需要改的收口点，
#: 回到「只 static 已实现」只需把它从本元组移出（engine.py 的 RuntimeError 守卫会立刻响亮失败）。
IMPLEMENTED_MODES: Final[tuple[str, ...]] = (STATIC, THREADED)

#: 默认值。**永不改变**：改它等于改变所有现网行为的默认语义。
DEFAULT_MODE: Final[str] = STATIC

#: 非法取值的**枚举化**原因（MUST-06：禁止把任意原始值塞进 label 造成基数爆炸）。
REASON_UNKNOWN_TOKEN: Final[str] = "unknown_token"

_frozen_mode: str | None = None
_frozen_raw: str | None = None
#: 是否已解析过。⚠️ 不能用 ``_frozen_raw is None`` 当这个标志 —— ``None`` 是"未设置"的
#: **合法值**，与"尚未解析"撞在一起（会让冻结语义在未设场景下失效，被测试抓到过）。
_resolved: bool = False
_warned_unimplemented = False


def parse_conn_mode(raw: str | None) -> tuple[str, bool]:
    """**纯函数**：原始值 → ``(mode, valid)``（不读环境变量，测试直接传字符串即可）。

    - ``None``（未设置）→ ``(static, True)`` —— 合法默认
    - **精确** ``static`` / ``threaded`` → ``(该值, True)``（大小写敏感、不 trim）
    - 其余一切 → ``(static, False)``（含显式空串；严禁 truthy 强转、严禁别名）

    为什么 `None` 与 `""` 要区别对待：``os.getenv`` 对「未设」返回 ``None``、对 ``X=`` 返回 ``""``；
    「没设」是正常默认，「设成空」是想设没设对 —— 后者必须响亮报错。
    """
    if raw is None:
        return DEFAULT_MODE, True
    if raw in VALID_MODES:
        return raw, True
    return DEFAULT_MODE, False


def raw_mode() -> str | None:
    """返回环境变量的原始值（**不去空白、不改大小写**）；未设置时返回 ``None``。

    ⚠️ 必须区分 ``None``（未设）与 ``""``（显式设空）—— 两者的语义不同，见 :func:`parse_conn_mode`。
    """
    return os.environ.get(ENV_KEY)


def source_of(raw: str | None) -> str:
    """模式来源：``env``（显式设置过，含设成空串）或 ``default``（未设置）。"""
    return "default" if raw is None else "env"


def is_implemented(mode: str) -> bool:
    """该模式是否已真正实现。"""
    return mode in IMPLEMENTED_MODES


def resolve() -> str:
    """**启动期调用一次**：读环境变量 → 解析 → 写日志/指标 → 冻结并返回生效模式。

    幂等：重复调用返回同一个冻结值（MUST-05：不得每请求重读）。
    """
    global _frozen_mode, _frozen_raw, _resolved
    if _resolved:
        assert _frozen_mode is not None
        return _frozen_mode

    raw = raw_mode()
    requested, valid = parse_conn_mode(raw)
    source = source_of(raw)
    implemented = is_implemented(requested)
    effective = requested if implemented else DEFAULT_MODE
    # ⚠️ degraded 必须在覆盖 mode 之前算出来（早先版本在覆盖后判断，导致指标恒为 0）
    degraded = (not valid) or (effective != requested)

    if not valid:
        _report_invalid(raw)
    if not implemented:
        _report_degraded(raw)

    _frozen_raw = raw
    _frozen_mode = effective
    _resolved = True
    _publish_metrics(mode=effective, source=source, degraded=degraded)

    logger.info(
        "[DBConnMode] 生效模式=%s（来源=%s，原始值=%r，threaded 是否已实现=%s）",
        effective,
        source,
        raw,
        THREADED in IMPLEMENTED_MODES,
    )
    return effective


def _report_invalid(raw: str | None) -> None:
    """非法取值：**响亮降级**（ERROR 日志 + 计数），不中止启动。"""
    hint = "注意这是**配置错误**：请改正，否则你以为切换了连接模型而实际上没有。" if raw is not None else ""
    logger.error(
        "[DBConnMode] %s 取值非法：%r —— 合法取值只有 %s（已回落 %s 继续启动）。%s",
        ENV_KEY,
        raw,
        " | ".join(VALID_MODES),
        DEFAULT_MODE,
        hint,
    )
    try:
        from backend.src.shared.core.metrics import record_conn_mode_invalid

        record_conn_mode_invalid(REASON_UNKNOWN_TOKEN)
    except Exception:  # pragma: no cover - 指标不可用不得影响启动
        logger.debug("[DBConnMode] 非法取值计数失败", exc_info=False)


def _report_degraded(raw: str) -> None:
    """某合法取值**未实现**的降级告警：**一次进程只喊一次**，但必须足够刺眼。

    注：THREADED 已于 2026-09-27 在 D03/D04 落地，本函数现在只是防御性安全网 ——
    仅当有人把某个 VALID 取值标成「已实现」却没在 engine.py / connection_factory 加分支时才触发。
    """
    global _warned_unimplemented
    if _warned_unimplemented:
        return
    _warned_unimplemented = True
    logger.error(
        "[DBConnMode] %s=%r 对应模式尚未真正实现，**已降级为 %s 继续运行**。"
        "这不是故障但不达预期：请确认该模式在 engine.py / connection_factory 已落地分支，"
        "否则连接模型不会按预期工作。",
        ENV_KEY,
        raw.strip(),
        DEFAULT_MODE,
    )


def _publish_metrics(*, mode: str, source: str, degraded: bool) -> None:
    try:
        from backend.src.shared.core.metrics import record_conn_mode

        record_conn_mode(mode=mode, source=source, degraded=degraded)
    except Exception:  # pragma: no cover - 指标不可用不得影响启动
        logger.debug("[DBConnMode] 指标发布失败", exc_info=False)


def get_conn_mode() -> str:
    """返回**冻结**的生效模式；若尚未 ``resolve()`` 则先解析一次（惰性兜底）。"""
    return _frozen_mode if _frozen_mode is not None else resolve()


def describe() -> dict[str, Any]:
    """给 ``/health`` / ``/features`` 用的只读快照。**本函数永不抛异常**。

    健康检查是探针，任何配置错误都不该让它 500 —— 配置错要能**被看到**，而不是让探针死掉。
    """
    raw = _frozen_raw if _resolved else raw_mode()
    mode, valid = parse_conn_mode(raw)
    implemented = is_implemented(mode)
    effective = mode if implemented else DEFAULT_MODE
    return {
        "env": ENV_KEY,
        "requested": mode,
        # 保留原始值本身（None = 未设置；"" = 显式设空 —— 两者语义不同，不折叠）
        "raw": raw,
        "effective": effective,
        "source": source_of(raw),
        "valid": valid,
        "implemented": implemented,
        "degraded": (not valid) or (mode != effective),
        "resolved": _resolved,
        "default": DEFAULT_MODE,
        "valid_values": list(VALID_MODES),
        "implemented_values": list(IMPLEMENTED_MODES),
    }


def reset_state_for_tests() -> None:
    """仅供测试：清冻结值（含"已解析"标志）与"已告警"标记。"""
    global _frozen_mode, _frozen_raw, _resolved, _warned_unimplemented
    _frozen_mode = None
    _frozen_raw = None
    _resolved = False
    _warned_unimplemented = False


__all__ = [
    "DEFAULT_MODE",
    "ENV_KEY",
    "IMPLEMENTED_MODES",
    "REASON_UNKNOWN_TOKEN",
    "STATIC",
    "THREADED",
    "VALID_MODES",
    "describe",
    "get_conn_mode",
    "is_implemented",
    "parse_conn_mode",
    "raw_mode",
    "reset_state_for_tests",
    "resolve",
    "source_of",
]
