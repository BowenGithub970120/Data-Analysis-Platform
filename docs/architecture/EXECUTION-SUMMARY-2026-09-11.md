# 架构一致性审计 + 落地 — 执行总结（2026-09-11）

> 全部基于 AST 扫描 / 运行时验证 / git 事实，零推测。本文件为本次「全部执行」收尾概览。

## 已完成（4 项剩余工作全部执行）

### 1. 跨模块 import 门禁（P0 防技术债再生核心项）

- `scripts/architecture_check.py` 新增 `--cross-module` 子命令。
- 基于 **AST 实测基线**（11 对跨 app 依赖）构建 `ALLOWED_CROSS_APP_DEPS` allowlist（含 `backend.services` 聚合层）。
- 越界跨模块 import → **FAIL**；app 级循环依赖 / 跨层（infra→domain）→ **WARN**。
- 实测结果：**0 FAIL / 5 WARN**（4 条已知 infra→domain + 1 条 `market_data↔backtest` 循环）。
- 不破坏既有 `--all` 检查（18 模块仍 0 错 0 警）。

### 2. ADR-016 文档补齐（与代码一致）

- 豁免清单补 `market_insight_service.py` facade、`dashboard_aggregate.py`、循环依赖说明、跨模块门禁引用。

### 3. 事件下游接线（crawler→normalize→analytics 试点补全）

- **语义诚实修正**：原草稿让 crawler 直接发 `NORMALIZED`（假装采集=归一化）已**回退**——事实是 P3 归一化在读取层 `query_table`，crawler 写原始数据。
- 正确做法：crawler 只发 `CRAWL_COMPLETED`；`handle_crawl_completed` 作为事件链起点驱动发布 `NORMALIZED`；`handle_normalized_refresh_read_models` 订阅刷新读模型接入点（当前仅日志，不臆测写库）。
- 回归测试补 `test_normalized_subscriber_registered_and_dispatches` + `test_new_event_types_defined`。

### 4. ADR-026 双事件总线统一（Proposed）

- 事实：两套不兼容总线（`core/events` 枚举单例 vs `src/shared/events` 类名字符串）。
- `src/shared/events` 唯一生产消费者是 `strategies/application/factor_strategy_bridge.py`（仅 subscribe，handler 读 `event.factor_id` 属性）。
- 推荐 Option A：`core/events` 单一真相源 + `shared` 降级为适配层（可逆、迁移面仅 1 个生产模块）。

## 验证（提交前）

- ruff format/check：全过
- 事件接线测试：6 passed
- 跨模块门禁：0 FAIL

## 提交

- commit `46a92f07`（develop），5 文件 / 280 增 / 9 删，husky 全绿。

## 仍未解决的技术债（非本次范围，已记录在 WARN / ADR）

- `market_data↔backtest` 循环依赖（WARN，待解耦）
- 4 条 `infra→domain` 已知跨层依赖（WARN）
- 双事件总线合并（ADR-026 Proposed，待拍板后实施）

## 关联交付物

- `docs/ADR/ADR-025-backend-async-eventbus.md`（Accepted，试点落地）
- `docs/ADR/ADR-026-backend-eventbus-unification.md`（Proposed）
- `docs/ADR/ADR-016-ddd-orchestration-exemption.md`（豁免清单已补）
- `docs/architecture/PHASE0-conformance-audit.md`（审计 + 重新定性）
- `scripts/architecture_check.py`（跨模块门禁）
