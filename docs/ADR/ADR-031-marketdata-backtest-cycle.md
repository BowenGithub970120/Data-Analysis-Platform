# ADR-031: market_data ↔ backtest 循环拆解（共享指标内核）

- 状态：Accepted（方案 a 已实施）
- 日期：2026-09-12
- 关联：ADR-027（跨模块技术债治理）、ADR-029（双轨收敛）

## 1. 问题

`architecture_check.py --cross-module` 报告 `market_data ↔ backtest` 循环依赖（5 WARN 之一）。经全量 grep 核实，循环的两条边均为 **infrastructure ↔ infrastructure** 的工具借用，双方 api/application/domain 零交叉：

| 边 | 位置 | 用途 |
| --- | --- | --- |
| market_data → backtest | `market_data/infrastructure/market_sktime/forecast.py:16` | 借用 `calculate_finance_metrics`（夏普/回撤等纯函数） |
| backtest → market_data | `backtest/infrastructure/regime_service.py:16`、`backtest_execution.py:568`、`experiment_service.py:22` | 借用 `DataAPI` / `MarketDataAdapter` 拉 OHLCV/K线 |

**类型判定：共享 infra 工具型循环**（非共享实体、非业务互调）。

## 2. 附带纠正

ADR-029 中"market_insight 555 端点全在 domain/infra"的统计口径有误：market-insight 域实际为 **2 个路由文件 / 29 个端点**，且路由为薄路由（业务在 DDD application/infra 内）。本次一并完成 ADR-029 第一步（路由迁入 `apps/market_insight/api/routers/`，路径前缀不变）。

## 3. 备选方案

| 方案 | 说明 | 结论 |
| --- | --- | --- |
| a. 提取共享内核 | 把与 backtest 业务无关的纯函数库 `finance_metrics.py` 迁至 `src/shared/metrics/` | ✅ **采用并实施** |
| b. backtest 定义 QuotePort 协议注入 | 反向解耦 backtest→market_data 的三处行情取数 | 备选（当前 backtest→market_data 为单向合规 infra 消费，无需动） |
| c. 事件总线解耦 | 用 core/events 通知替代直接 import | ❌ 循环两边均需**同步返回值**（指标数值/DataFrame），事件单向通知不适用 |

## 4. 已实施改动（方案 a）

1. `finance_metrics.py` 整体迁移：`backtest/infrastructure/` → `backend/src/shared/metrics/finance_metrics.py`（纯函数库，仅依赖 math/numpy/pandas）。
2. 唯一消费者 `market_sktime/forecast.py` import 更新为 `backend.src.shared.metrics.finance_metrics`。
3. 测试 import 同步更新（`tests/test_finance_metrics.py`、`tests/services/test_finance_metrics.py`）。
4. `scripts/architecture_check.py`：`ALLOWED_CROSS_APP_DEPS` 移除 `("market_data", "backtest")`（门禁只减不增）。

**实测**：`--cross-module` 0 FAIL / 4 WARN（循环 WARN 消除；剩余 4 条为已知 infra→domain 依赖，属 ADR-027 继续治理项）。

## 5. 后续

- [ ] 若 backtest 需要支持多行情源切换/单测不依赖 easyxt，再启动方案 b（QuotePort 注入，改动 3 文件 + 组合根）。
- [ ] market_data 侧 `market_insight_service.py` facade 的 3 条 infra→domain WARN：待 market_insight 域 api 层稳定后删除 facade 一并消除。
