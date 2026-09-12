# ADR-032: legacy 路由全量迁入 DDD apps（除永久保留域）

- 状态：Accepted（已实施）
- 日期：2026-09-12
- 关联：ADR-028（双轨收敛排期）、ADR-029/029A（market 域收官）

## 1. 决策

`backend/routers/` 下除**永久保留**的 beef + sktime 外，其余五域（quant / system / monitoring / performance / gateway，约 456 端点 / 45 文件）整体物理迁入 `backend/src/apps/<域>/api/`，路径前缀全部不变，前端零感知。

**quant 域按服务依赖拆散归位**（每个路由文件实际消费哪个 app 的 service 就去哪个 app 的 api 层），而非建 `apps/quant` 过渡伞：

| 归属 app | 迁入路由 |
| --- | --- |
| `apps/backtest/api/` | advanced、backtrader、comparison、experiment、regime、performance（quant 绩效）、backtrader_execution（SKIP 桥）、backtrader_schemas（SKIP） |
| `apps/strategies/api/` | factor 聚合族（factor_router + advanced/analysis/editor/tools + \_factor_models + factor_schemas）、strategy、strategy_template、strategy_version、scoring |
| `apps/trading/api/` | paper_trade、exchange、risk_manager |
| `apps/datacenter/api/` | data_center |
| `apps/monitor/api/` | notification（服务在 monitor.infrastructure.notification_service） |
| `apps/workflow/api/`（新建 api 层） | workflow、node_registry_router（保持 SKIP，维持未注册现状） |
| `apps/system/api/`（新建 app） | base_data、cache、dict、health、log_viewer、logs、metrics、quant_bridge、upload、easyxt/（8 文件整包） |
| `apps/monitoring/api/`（新建 app） | alert |
| `apps/performance/api/`（新建 app） | break_even、performance、report |
| `apps/gateway/api/`（新建 app） | gateway、gateway_ws |

同时删除 `system/base_data.py` shim（零消费者）与 `backend/routers/{quant,system,monitoring,performance,gateway}/` 空壳目录。

## 2. registry 与门禁调整

- `_LEGACY_ROUTER_MODULES` 32 条迁至 `_DDD_ROUTER_MODULES`；`_SKIP_MODULES`/`_ROUTER_OVERRIDES`/`_SKIP_ROUTERS` 同步改路径；五域包级 SKIP 条目删除。
- `_DOMAIN_FROM_PATH` 仅新增 `workflow: Workflow`（system/monitoring/performance/gateway 原本就有映射）。
- **域标签变化**：quant 各路由按新 app 归属变为 Quant(backtest 系)/Strategies/Trading/Datacenter/Monitor/Workflow；system 域保持 System。按域聚合的监控/日志需留意。
- **门禁可见性扩展**：legacy 路由此前不在 `--cross-module` 扫描范围，迁入 apps 后暴露 6 组既有跨模块依赖（system→market_data/backtest/monitor、gateway→trading、monitoring→monitor、performance→backtest），如实加入 ALLOWED_CROSS_APP_DEPS 并注明来源；同时移除已消解的 `("market_data","backtest")` 条目（ADR-031）。实测 **0 FAIL / 0 WARN**。

## 3. 迁移过程中发现并修复

- `data/app/unified.db` 的 `quant_paper_orders` 表缺 `biz_req_no` 列（幂等三件套落地时模型加了列、开发库未做 ALTER，启动建索引会失败）。已备份 `data/app/backups/unified_backup_before_biz_req_no_20260912.db` 后补列 + 唯一索引 `uq_quant_paper_orders_biz_req`。
- pyproject per-file-ignores 中 gateway_ws 的 F821 豁免路径同步更新。

## 4. 收敛终态

- `backend/routers/` 仅剩：`beef/`（65 端点，永久保留）、`sktime/`（26 端点，永久保留）、`__init__.py`。
- 后续演进项（不阻塞）：system 域与 market_data 的 easyxt 耦合收敛、quant 路由随业务演进继续下沉 application 层、前端混调 legacy 路径渐进替换。
