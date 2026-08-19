> ℹ️ 本文档仅覆盖 `unified.db` 主库的 ORM 表（31张）。完整 DB 清单见 `docs/database/db-inventory.md`。业务库 schema 见各业务模块文档。

# unified-db-schema.md — 数据库 Schema 文档

> **生成日期**: 2026-06-01 **总表数**: 31 张（SQLAlchemy ORM 定义） **数据库**: SQLite（主库 `database/data/unified.db`）→ PostgreSQL（Phase 8 双轨支持） **迁移管理**: Alembic（初始版本 `9ab62dacebdb`）

---

## 目录

| 域 | 表 | 说明 |
| --- | --- | --- |
| 回测 | `backtest_history`, `quant_backtests`, `quant_backtest_orders`, `quant_backtest_positions` | 回测历史+新版回测引擎 |
| 策略 | `quant_strategies`, `quant_strategy_versions`, `quant_strategy_trades`, `quant_strategy_positions` | 策略CRUD+版本+交易+持仓 |
| 模拟交易 | `quant_paper_accounts`, `quant_paper_orders`, `quant_paper_positions` | 模拟盘账户/委托/持仓 |
| 交易所 | `quant_exchange_account` | 交易所API密钥（Fernet加密） |
| 信号 | `quant_signal_log`, `quant_strategy_notification`, `quant_notification_config` | 信号记录+通知渠道 |
| 告警 | `quant_alert_rules`, `quant_alert_events`, `quant_alert_channel_settings` | 告警规则+事件+渠道配置 |
| 工作流 | `quant_workflow`, `quant_workflow_run`, `quant_workflow_log`, `quant_workflow_node_output` | 可视化工作流+执行+日志 |
| 实验 | `quant_experiment`, `quant_experiment_result` | A/B实验+结果对比 |
| 时序预测 | `sktime_model_records`, `sktime_prediction_records`, `sktime_templates`, `sktime_impulse_scenarios`, `sktime_versions`, `sktime_bias_reviews` | sktime时序建模+预测+模板+脉冲+版本+偏差复盘 |
| 市场洞察 | `market_insight_forecast_versions` | CPI/PPI预测版本管理 |

---

## 表结构详情

### backtest_history

回测历史记录（旧版，保留兼容）。

| 列名                   | 类型         | 约束     | 说明               |
| ---------------------- | ------------ | -------- | ------------------ |
| id                     | VARCHAR      | PK       | 主键               |
| strategy_id            | VARCHAR      | NULL     | 策略ID             |
| strategy_name          | VARCHAR(100) | NOT NULL | 策略名称           |
| strategy_type          | VARCHAR(50)  | NOT NULL | 策略类型           |
| asset_type             | VARCHAR(20)  | NOT NULL | 资产类型           |
| stock_code             | VARCHAR(20)  | NOT NULL | 股票代码           |
| stock_name             | VARCHAR(50)  | NOT NULL | 股票名称           |
| start_date             | VARCHAR(20)  | NOT NULL | 回测起始日         |
| end_date               | VARCHAR(20)  | NOT NULL | 回测结束日         |
| total_return           | FLOAT        | NOT NULL | 总收益率           |
| annual_return          | FLOAT        | NOT NULL | 年化收益率         |
| max_drawdown           | FLOAT        | NOT NULL | 最大回撤           |
| sharpe_ratio           | FLOAT        | NOT NULL | 夏普比率           |
| win_rate               | FLOAT        | NOT NULL | 胜率               |
| profit_loss_ratio      | FLOAT        | NOT NULL | 盈亏比             |
| calmar_ratio           | FLOAT        | NOT NULL | 卡玛比率           |
| returns_json           | TEXT         | NULL     | 收益率序列(JSON)   |
| equity_curve_json      | TEXT         | NULL     | 权益曲线(JSON)     |
| timestamps_json        | TEXT         | NULL     | 时间戳序列(JSON)   |
| trades_json            | TEXT         | NULL     | 交易记录(JSON)     |
| summary_json           | TEXT         | NULL     | 摘要指标(JSON)     |
| alpha                  | FLOAT        | NULL     | Alpha              |
| beta                   | FLOAT        | NULL     | Beta               |
| volatility             | FLOAT        | NULL     | 波动率             |
| benchmark_symbol       | VARCHAR(20)  | NULL     | 基准代码           |
| benchmark_returns_json | TEXT         | NULL     | 基准收益序列(JSON) |
| relative_return        | FLOAT        | NULL     | 相对收益           |
| note                   | TEXT         | NULL     | 备注               |
| created_at             | VARCHAR(30)  | NOT NULL | 创建时间           |

### quant_backtests

新版回测引擎主表。

| 列名                  | 类型         | 约束     | 说明                           |
| --------------------- | ------------ | -------- | ------------------------------ |
| id                    | INTEGER      | PK       | 自增主键                       |
| strategy_id           | VARCHAR      | NOT NULL | 策略ID                         |
| name                  | VARCHAR(100) | NOT NULL | 回测名称                       |
| start_date            | VARCHAR(20)  | NOT NULL | 起始日期                       |
| end_date              | VARCHAR(20)  | NOT NULL | 结束日期                       |
| initial_capital       | FLOAT        | NOT NULL | 初始资金                       |
| commission            | FLOAT        | NOT NULL | 手续费率                       |
| status                | VARCHAR(20)  | NOT NULL | 状态(running/completed/failed) |
| final_value           | FLOAT        | NULL     | 最终资产                       |
| total_return          | FLOAT        | NULL     | 总收益                         |
| annual_return         | FLOAT        | NULL     | 年化收益                       |
| sharpe_ratio          | FLOAT        | NULL     | 夏普比率                       |
| max_drawdown          | FLOAT        | NULL     | 最大回撤                       |
| max_drawdown_duration | INTEGER      | NULL     | 最大回撤持续天数               |
| win_rate              | FLOAT        | NULL     | 胜率                           |
| profit_loss_ratio     | FLOAT        | NULL     | 盈亏比                         |
| total_trades          | INTEGER      | NULL     | 总交易次数                     |
| result_json           | TEXT         | NULL     | 完整结果(JSON)                 |
| equity_curve_json     | TEXT         | NULL     | 权益曲线(JSON)                 |
| trades_json           | TEXT         | NULL     | 交易明细(JSON)                 |
| created_at            | VARCHAR(30)  | NOT NULL | 创建时间                       |
| updated_at            | VARCHAR(30)  | NOT NULL | 更新时间                       |

### quant_backtest_orders

回测委托单。

| 列名            | 类型        | 约束     | 说明       |
| --------------- | ----------- | -------- | ---------- |
| id              | INTEGER     | PK       | 自增主键   |
| backtest_id     | INTEGER     | NOT NULL | 关联回测ID |
| stock_code      | VARCHAR(20) | NOT NULL | 股票代码   |
| side            | VARCHAR(10) | NOT NULL | 买/卖      |
| order_type      | VARCHAR(10) | NOT NULL | 订单类型   |
| price           | FLOAT       | NULL     | 委托价格   |
| quantity        | INTEGER     | NOT NULL | 委托数量   |
| filled_quantity | INTEGER     | NULL     | 成交数量   |
| avg_fill_price  | FLOAT       | NULL     | 成交均价   |
| status          | VARCHAR(20) | NOT NULL | 订单状态   |
| commission      | FLOAT       | NULL     | 手续费     |
| pnl             | FLOAT       | NULL     | 盈亏       |
| created_at      | VARCHAR(30) | NOT NULL | 创建时间   |
| filled_at       | VARCHAR(30) | NULL     | 成交时间   |

### quant_backtest_positions

回测持仓（联合主键）。

| 列名          | 类型        | 约束     | 说明       |
| ------------- | ----------- | -------- | ---------- |
| backtest_id   | INTEGER     | PK       | 关联回测ID |
| stock_code    | VARCHAR(20) | PK       | 股票代码   |
| quantity      | INTEGER     | NOT NULL | 持仓数量   |
| avg_cost      | FLOAT       | NOT NULL | 平均成本   |
| current_price | FLOAT       | NOT NULL | 当前价格   |
| realized_pnl  | FLOAT       | NOT NULL | 已实现盈亏 |
| updated_at    | VARCHAR(30) | NOT NULL | 更新时间   |

### quant_strategies

策略主表。

| 列名              | 类型         | 约束     | 说明           |
| ----------------- | ------------ | -------- | -------------- |
| id                | VARCHAR      | PK       | UUID           |
| user_id           | VARCHAR      | NOT NULL | 所属用户       |
| name              | VARCHAR(100) | NOT NULL | 策略名称       |
| description       | TEXT         | NULL     | 描述           |
| code              | TEXT         | NULL     | 策略代码       |
| params            | TEXT         | NULL     | 参数配置(JSON) |
| asset_class       | VARCHAR(20)  | NULL     | 资产类别       |
| status            | VARCHAR(20)  | NULL     | 状态           |
| tags              | TEXT         | NULL     | 标签(JSON)     |
| template_id       | VARCHAR      | NULL     | 来源模板ID     |
| latest_evaluation | TEXT         | NULL     | 最新评估(JSON) |
| score             | FLOAT        | NULL     | 评分           |
| created_at        | VARCHAR(30)  | NOT NULL | 创建时间       |
| updated_at        | VARCHAR(30)  | NOT NULL | 更新时间       |

### quant_strategy_versions

策略版本历史。

| 列名         | 类型        | 约束     | 说明         |
| ------------ | ----------- | -------- | ------------ |
| id           | VARCHAR     | PK       | UUID         |
| strategy_id  | VARCHAR     | NOT NULL | 策略ID       |
| version_name | VARCHAR(80) | NOT NULL | 版本名       |
| code         | TEXT        | NULL     | 版本代码快照 |
| params       | TEXT        | NULL     | 版本参数快照 |
| summary      | TEXT        | NULL     | 版本摘要     |
| is_default   | INTEGER     | NULL     | 是否默认版本 |
| created_at   | VARCHAR(30) | NOT NULL | 创建时间     |

### quant_paper_accounts / quant_paper_orders / quant_paper_positions

模拟盘三件套：账户、委托、持仓。字段与实盘交易结构对称。

### quant_exchange_account

交易所密钥（加密存储）。

| 关键列               | 说明                      |
| -------------------- | ------------------------- |
| api_key_encrypted    | BLOB, Fernet 加密         |
| secret_encrypted     | BLOB, Fernet 加密         |
| passphrase_encrypted | BLOB, Fernet 加密（可选） |

### quant_workflow / quant_workflow_run / quant_workflow_log / quant_workflow_node_output

工作流四件套：定义(graph_json)、执行、日志、节点输出。

### sktime\_\* 系列表

时序预测域：模型记录 → 预测记录 → 模板 → 脉冲场景 → 版本 → 偏差复盘，完整覆盖 sktime 建模生命周期。

### market_insight_forecast_versions

市场洞察预测版本管理，支持 CPI/PPI 等宏观指标预测的版本追踪。

---

## 关系图（简化）

```
quant_strategies ──1:N── quant_strategy_versions
                 ──1:N── quant_strategy_trades
                 ──1:N── quant_strategy_positions
                 ──1:N── quant_backtests
                 ──1:N── quant_signal_log
                 ──1:N── quant_experiment
                 ──1:N── quant_workflow

quant_backtests ──1:N── quant_backtest_orders
               ──1:1── quant_backtest_positions

quant_paper_accounts ──1:N── quant_paper_orders
                    ──1:N── quant_paper_positions

quant_workflow ──1:N── quant_workflow_run ──1:N── quant_workflow_log
                                              ──1:N── quant_workflow_node_output

sktime_model_records ──1:N── sktime_prediction_records
sktime_templates ── 可被 sktime_impulse_scenarios 引用
sktime_versions ── 关联 sktime_bias_reviews
```

---

## 数据库连接

| 场景       | 连接方式                              | 代码位置                     |
| ---------- | ------------------------------------- | ---------------------------- |
| ORM 同步   | `Depends(get_db)`                     | `backend/db/registry.py`     |
| ORM 异步   | `Depends(get_async_db)`               | `backend/db/async_engine.py` |
| 原始 SQL   | `registry.get_db_connection(db_name)` | `backend/db/db_init.py`      |
| 连接池管理 | `DatabaseRegistry` 统一注册 14 个库   | `backend/db/db_init.py`      |

---

> 本文档由 Alembic ORM 模型自动提取生成，如有修改请同步更新 ORM 定义。
