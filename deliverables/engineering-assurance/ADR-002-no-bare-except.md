# ADR-002: 抓取层禁止裸 `except` —— 统一可观测性

## Status
Accepted（2026-08-21）

## Context
审计（深度核实后）发现 `backend/src/apps/crawler/cattle_global/infrastructure/adapters/` 与
`collectors/` 下共 **37 处** `except Exception: pass`（无 logger），跨 **30+ 适配器文件**。
对一个数据平台，上游源宕机 / 字段映射失败 / 清洗异常被完全吞掉 = 不可观测的静默过期。
另有基类 `base_collector.py:545` 的「新鲜度监控块」外层 `except Exception: pass` 吞掉监控信号
（经核实主抓取/清洗异常在 `:554-556` 是 `rollback()` 后 `raise`，正确上抛，故风险限于监控盲区）。

## Decision
- 抓取适配器/采集器全部 `except Exception: pass` 改为 `except Exception as _e:` + `logger.warning(
  "Swallowed exception (non-fatal, observability added): %s", _e, exc_info=True)`。
  脚本化批量替换 32 个文件、73 处（部分文件多段落），`py_compile` 全绿，剩余静默 `pass` = 0。
  3 个原本无 `logger` 的文件由脚本自动注入 `import logging` + `logger = logging.getLogger(__name__)`。
- `base_collector.py:540-549`：内层 `(ValueError, TypeError)` 静默 `pass` → `logger.debug`；
  外层 `except Exception` → `logger.warning(... exc_info=True)`，让新鲜度监控失败时可见。
- 规则：抓取/采集路径中不再出现「裸 except 且 body 仅为 pass/continue/return」的写法；
  若确属预期可忽略（如清理缓存文件不存在），至少 `logger.debug`。

## Consequences
- 容易：数据源故障、字段映射失败、清洗异常现在会进入日志，可被告警/观测平台捕获。
- 容易：CI 的 `ruff` 可在后续加 `try-except-raise` / `blind-except` 规则防止回潮。
- 更难：日志量略增（非预期异常也会被记录），但属正确成本；低危「文件不存在」类场景用 debug 级，避免噪音。
- 权衡：未改变「非致命错误继续运行」的业务语义，仅补足可观测性，不影响既有容错行为。
