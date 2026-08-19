# ADR-014: 日志输出标准化（print → logger）

## Status

Accepted (2026-07-21)

## Context

审计发现后端核心业务代码中大量使用 `print()` 进行日志输出，涉及：

- 63 个文件，约 869 条 print 语句
- 29 个文件已有 logger 但未使用
- 34 个文件需要添加 logger

`print()` 的问题：

- 输出到 stdout，无法控制级别和格式
- 无法重定向到文件或日志聚合系统
- 无法在生产环境关闭调试输出
- 与项目已有的 loguru/structlog 体系不一致

## Decision

### 强制规则

1. **核心业务代码禁止使用 `print()`** — 使用 `logger.info/warning/error/debug`
2. **脚本/CLI 工具可以使用 `print()`** — 一次性脚本、诊断脚本保留 print
3. **日志级别映射规则**：
   - `[ERROR]`/`[FAIL]`/`失败` → `logger.error()`
   - `[WARN]`/`[WARNING]`/`警告` → `logger.warning()`
   - `[OK]`/`[INFO]`/`成功` → `logger.info()`
   - `[DEBUG]`/`调试` → `logger.debug()`

### 修复范围

- 核心业务代码：30 个文件，470 条 print 替换为 logger
- 排除：一次性脚本（`scripts/`）、诊断脚本（`diagnose_*`）、docstring 示例、IPC 通信（`scrapy_spiders/runner.py`）
- 保留：`builtins.print` 在 backtrader 策略中的使用（需要绕过 bt 的日志重定向）

### 不做的事

- 不删除一次性脚本和诊断脚本中的 print（它们独立运行，不接入日志系统）
- 不处理 `easyxt_core/worldquant_operators.py` 中 `if __name__ == "__main__"` 块的 print（演示代码）

## Consequences

### 正面

- 日志输出统一可管理（级别过滤、格式统一、文件持久化）
- 生产环境可关闭调试日志，减少噪音
- 与项目日志体系（loguru/structlog）完全一致

### 负面

- 部分文件增加了 logger import 开销（可忽略）

### 风险

- 低：自动替换脚本使用启发式级别映射，可能需要人工调整部分日志级别
