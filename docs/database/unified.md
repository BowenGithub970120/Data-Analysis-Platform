# Unified DB Schema

> 最后更新: 2026-07-25路径: `data/app/unified.db` 引擎: SQLite 3表总数: 62

## 概述

Unified 是项目的核心共享数据库，承载跨模块的公共数据，包括量化交易、回测、策略、市场洞察、宏观分析、LLM 配置、爬虫检查点等。

## 表清单

### 量化交易模块

| 表名                          | 说明         | 行数 |
| ----------------------------- | ------------ | ---- |
| `quant_strategies`            | 量化策略定义 | 0    |
| `quant_strategy_versions`     | 策略版本历史 | 0    |
| `quant_strategy_positions`    | 策略持仓     | 0    |
| `quant_strategy_trades`       | 策略交易记录 | 0    |
| `quant_strategy_notification` | 策略通知配置 | 0    |
| `quant_paper_accounts`        | 模拟账户     | 68   |
| `quant_paper_orders`          | 模拟订单     | 1    |
| `quant_paper_positions`       | 模拟持仓     | 0    |
| `quant_signal_log`            | 信号日志     | 0    |
| `quant_exchange_account`      | 交易所账户   | 0    |
| `quant_notification_config`   | 通知配置     | 1    |

### 回测模块

| 表名                         | 说明         | 行数  |
| ---------------------------- | ------------ | ----- |
| `quant_backtests`            | 回测任务     | 44    |
| `quant_backtest_comparisons` | 回测对比结果 | 1,040 |
| `quant_backtest_orders`      | 回测订单     | 0     |
| `quant_backtest_positions`   | 回测持仓     | 0     |
| `backtest_history`           | 回测历史记录 | 0     |

### 工作流模块

| 表名                         | 说明           | 行数 |
| ---------------------------- | -------------- | ---- |
| `quant_workflow`             | 量化工作流定义 | 3    |
| `quant_workflow_run`         | 工作流执行记录 | 0    |
| `quant_workflow_log`         | 工作流日志     | 0    |
| `quant_workflow_node_output` | 工作流节点输出 | 0    |

### 实验模块

| 表名                      | 说明         | 行数 |
| ------------------------- | ------------ | ---- |
| `quant_experiment`        | 量化实验定义 | 0    |
| `quant_experiment_result` | 实验运行结果 | 0    |

### 告警模块

| 表名                           | 说明         | 行数 |
| ------------------------------ | ------------ | ---- |
| `quant_alert_rules`            | 告警规则定义 | 0    |
| `quant_alert_events`           | 告警事件记录 | 0    |
| `quant_alert_channel_settings` | 告警通道配置 | 0    |

### 市场洞察模块

| 表名                               | 说明             | 行数 |
| ---------------------------------- | ---------------- | ---- |
| `market_insight_forecast_versions` | 预测版本         | 1    |
| `market_insight_audit_logs`        | 审计日志         | 9    |
| `factor_definitions`               | 因子定义         | 0    |
| `factor_analysis_results`          | 因子分析结果     | 0    |
| `minerva_price_index`              | Minerva 价格指数 | 27   |

### sktime 预测模块

| 表名                        | 说明     | 行数 |
| --------------------------- | -------- | ---- |
| `sktime_model_records`      | 模型记录 | 337  |
| `sktime_prediction_records` | 预测记录 | 323  |
| `sktime_templates`          | 预测模板 | 13   |
| `sktime_versions`           | 版本记录 | 6    |
| `sktime_bias_reviews`       | 偏差审查 | 6    |
| `sktime_impulse_scenarios`  | 脉冲场景 | 12   |
| `forecast_reconciliation`   | 预测调协 | 0    |

### 宏观分析模块

| 表名                | 说明       | 行数  |
| ------------------- | ---------- | ----- |
| `macro_source_data` | 宏观数据源 | 1,808 |

### LLM 模块

| 表名                   | 说明       | 行数 |
| ---------------------- | ---------- | ---- |
| `llm_providers`        | LLM 提供商 | 1    |
| `llm_prompt_templates` | 提示词模板 | 6    |
| `llm_usage_logs`       | 使用日志   | 0    |

### 代码生成器模块

| 表名              | 说明       | 行数 |
| ----------------- | ---------- | ---- |
| `gen_configs`     | 生成器配置 | 4    |
| `gen_histories`   | 生成历史   | 0    |
| `generated_table` | 生成的表   | 0    |

### 客户管理模块

| 表名                  | 说明     | 行数 |
| --------------------- | -------- | ---- |
| `customers`           | 客户信息 | 13   |
| `customer_categories` | 客户分类 | 6    |
| `contacts`            | 联系人   | 3    |

### 数据字典模块

| 表名         | 说明     | 行数 |
| ------------ | -------- | ---- |
| `dict_types` | 字典类型 | 37   |
| `dict_items` | 字典条目 | 321  |

### 监控模块

| 表名              | 说明     | 行数 |
| ----------------- | -------- | ---- |
| `monitor_metrics` | 监控指标 | 0    |
| `monitor_alerts`  | 监控告警 | 0    |

### 海运模块 (历史数据)

| 表名                  | 说明         | 行数 |
| --------------------- | ------------ | ---- |
| `shipping_routes`     | 海运航线     | 0    |
| `shipping_prices`     | 海运价格     | 0    |
| `scfis_futures`       | SCFIS 期货   | 0    |
| `shipping_crawl_logs` | 海运采集日志 | 0    |

> 注: 海运数据已迁移至 `data/app/shipping_freight.db`，unified.db 中对应表为空。

### 爬虫/基础设施模块

| 表名                   | 说明         | 行数  |
| ---------------------- | ------------ | ----- |
| `crawl_checkpoint`     | 爬虫检查点   | 1,243 |
| `crawl_log`            | 采集日志     | 0     |
| `break_even_scenarios` | 盈亏平衡场景 | 26    |

### 系统模块

| 表名              | 说明           | 行数 |
| ----------------- | -------------- | ---- |
| `alembic_version` | 数据库迁移版本 | 1    |

## 关键关系

```
quant_strategies (1) ──→ (N) quant_strategy_versions
quant_strategies (1) ──→ (N) quant_strategy_positions
quant_strategies (1) ──→ (N) quant_strategy_trades
quant_workflow (1) ──→ (N) quant_workflow_run
quant_workflow_run (1) ──→ (N) quant_workflow_node_output
customers (1) ──→ (N) contacts
customer_categories (1) ──→ (N) customers
dict_types (1) ──→ (N) dict_items
```

## 迁移历史

- 通过 Alembic 管理 schema 迁移
- 迁移脚本位于 `backend/alembic/versions/`
- 运行 `alembic upgrade head` 应用最新迁移
