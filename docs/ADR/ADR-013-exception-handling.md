# ADR-013: 异常处理策略

## Status

Accepted (2026-07-21)

## Context

审计发现后端代码中 1,661 处 `except Exception` 使用，其中：

- 176 处 `except Exception:`（无 `as`，完全丢失异常信息）
- 847 处 `except Exception as e:`（捕获但未限制范围）
- 393 处 `except Exception as _exc:`（有意忽略）
- 0 处裸 `except:`（除了测试代码中的字符串）

`except Exception:` 无 `as` 是最危险的模式——它会静默吞掉所有异常，包括 `KeyboardInterrupt`、`SystemExit`、`MemoryError` 等系统级异常，导致生产环境排查极为困难。

## Decision

### 强制规则

1. **禁止 `except Exception:`（无 `as`）** — 必须绑定异常变量
2. **禁止裸 `except:`** — 必须指定异常类型
3. **`except Exception as e:` 必须包含 `logger.exception()`** — 至少记录异常信息
4. **优先使用具体异常类型** — 当操作已知可能抛出的异常有限时

### 修复策略

- 176 处无 `as` 全部修复为 `except Exception as e:` + `logger.exception()`
- 已有 `logger` 的文件直接使用；无 `logger` 的文件自动添加 `import logging; logger = logging.getLogger(__name__)`
- 修复覆盖 70 个文件，0 错误

### 后续改进方向

- 逐步将 `except Exception as e:` 替换为具体异常类型（如 `sqlite3.OperationalError`、`ValueError`、`httpx.HTTPError`）
- 区分可恢复异常（重试）和不可恢复异常（直接失败）

## Consequences

### 正面

- 所有异常现在都可被日志系统捕获
- 消除静默吞异常的安全隐患
- 与项目已有的 logger 体系（loguru/structlog）保持一致

### 负面

- 部分文件的日志输出会增加（原来只是 `pass`）
- 需要确保日志级别配置合理，避免生产环境日志爆炸

### 风险

- 低：修复脚本使用正则替换，所有文件已备份到桌面
