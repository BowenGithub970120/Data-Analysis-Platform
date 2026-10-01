# 跨 App 契约清单（基线）

> 由 `backend/scripts/contract_inventory.py` 自动生成（Phase 3 动作 1 预备，ADR-049）。这是「跨 app 契约测试」的原材料：每个 app 的 `api/` 暴露面（routers）即其对外契约边界。架构门禁 `architecture_gate` 已强制 app 间只能 import 对方 `api/`，本清单把该边界显式化、可 diff。

共 26 个 app，66 个 router 模块，17 个显式 skip。

| app               | routers | skip |
| ----------------- | ------- | ---- |
| backtest          | 6       | 3    |
| backtrader_engine | 0       | 0    |
| beef_crawler      | 0       | 0    |
| business          | 1       | 0    |
| business_crawler  | 0       | 0    |
| code_generator    | 1       | 0    |
| crawler           | 2       | 0    |
| crm               | 1       | 0    |
| dashboard         | 2       | 0    |
| data              | 0       | 1    |
| datacenter        | 2       | 0    |
| futures_discount  | 1       | 0    |
| gateway           | 2       | 1    |
| iam               | 1       | 0    |
| llm_settings      | 1       | 0    |
| macro_analysis    | 1       | 0    |
| market_data       | 14      | 0    |
| market_insight    | 2       | 0    |
| monitor           | 3       | 0    |
| monitoring        | 1       | 1    |
| ollama            | 1       | 0    |
| performance       | 3       | 1    |
| strategies        | 6       | 1    |
| system            | 10      | 8    |
| trading           | 4       | 0    |
| workflow          | 1       | 1    |

## 各 app router 明细

### backtest

routers:

- `{'module': 'backend.src.apps.backtest.api.controllers'}`
- `{'module': 'backend.src.apps.backtest.api.backtrader_router'}`
- `{'module': 'backend.src.apps.backtest.api.comparison_router'}`
- `{'module': 'backend.src.apps.backtest.api.experiment_router'}`
- `{'module': 'backend.src.apps.backtest.api.performance_router'}`
- `{'module': 'backend.src.apps.backtest.api.regime_router'}`

skip:

- `backend.src.apps.backtest.api.advanced_router`
- `backend.src.apps.backtest.api.backtrader_execution`
- `backend.src.apps.backtest.api.backtrader_schemas`

### backtrader_engine

### beef_crawler

### business

routers:

- `{'module': 'backend.src.apps.business.api.controllers'}`

### business_crawler

### code_generator

routers:

- `{'module': 'backend.src.apps.code_generator.api.controllers'}`

### crawler

routers:

- `{'module': 'backend.src.apps.crawler.api.controllers'}`
- `{'module': 'backend.src.apps.crawler.cattle_global.api.router'}`

### crm

routers:

- `{'module': 'backend.src.apps.crm.api.controllers'}`

### dashboard

routers:

- `{'module': 'backend.src.apps.dashboard.api.controllers'}`
- `{'module': 'backend.src.apps.dashboard.api.console_controller'}`

### data

skip:

- `backend.src.apps.data.api.controllers`

### datacenter

routers:

- `{'module': 'backend.src.apps.datacenter.api.controllers'}`
- `{'module': 'backend.src.apps.datacenter.api.data_center_router'}`

### futures_discount

routers:

- `{'module': 'backend.src.apps.futures_discount.api.controllers'}`

### gateway

routers:

- `{'module': 'backend.src.apps.gateway.api.gateway_router', 'overrides': [{'router': 'gateway_protected_router', 'prefix': '/api/v1/gateway', 'domain': 'Gateway'}]}`
- `{'module': 'backend.src.apps.gateway.api.gateway_ws', 'overrides': [{'router': 'router', 'prefix': '/ws/gateway', 'domain': 'Gateway'}]}`

skip:

- `backend.src.apps.gateway.api.controllers`

### iam

routers:

- `{'module': 'backend.src.apps.iam.api.controllers'}`

### llm_settings

routers:

- `{'module': 'backend.src.apps.llm_settings.api.controllers'}`

### macro_analysis

routers:

- `{'module': 'backend.src.apps.macro_analysis.api.controllers'}`

### market_data

routers:

- `{'module': 'backend.src.apps.market_data.api.controllers'}`
- `{'module': 'backend.src.apps.market_data.api.market_price_controller'}`
- `{'module': 'backend.src.apps.market_data.api.macro_data_controller'}`
- `{'module': 'backend.src.apps.market_data.api.product_catalog_controller'}`
- `{'module': 'backend.src.apps.market_data.api.minerva_index_controller'}`
- `{'module': 'backend.src.apps.market_data.api.sktime_controller'}`
- `{'module': 'backend.src.apps.market_data.api.beef.article_crawler'}`
- `{'module': 'backend.src.apps.market_data.api.beef.articles'}`
- `{'module': 'backend.src.apps.market_data.api.beef.cifer_monitor'}`
- `{'module': 'backend.src.apps.market_data.api.beef.filter'}`
- `{'module': 'backend.src.apps.market_data.api.beef.meat_import'}`
- `{'module': 'backend.src.apps.market_data.api.beef.system_router'}`
- `{'module': 'backend.src.apps.market_data.api.beef.translate'}`
- `{'module': 'backend.src.apps.market_data.api.beef.wechat'}`

### market_insight

routers:

- `{'module': 'backend.src.apps.market_insight.api.routers.market_insight_router'}`
- `{'module': 'backend.src.apps.market_insight.api.routers.market_insight_ws_router'}`

### monitor

routers:

- `{'module': 'backend.src.apps.monitor.api.controllers'}`
- `{'module': 'backend.src.apps.monitor.api.ip_whitelist_controller'}`
- `{'module': 'backend.src.apps.monitor.api.notification_router'}`

### monitoring

routers:

- `{'module': 'backend.src.apps.monitoring.api.alert_router'}`

skip:

- `backend.src.apps.monitoring.api.controllers`

### ollama

routers:

- `{'module': 'backend.src.apps.ollama.api.controllers'}`

### performance

routers:

- `{'module': 'backend.src.apps.performance.api.break_even_router'}`
- `{'module': 'backend.src.apps.performance.api.performance_router'}`
- `{'module': 'backend.src.apps.performance.api.report_router'}`

skip:

- `backend.src.apps.performance.api.controllers`

### strategies

routers:

- `{'module': 'backend.src.apps.strategies.api.controllers'}`
- `{'module': 'backend.src.apps.strategies.api.factor_router'}`
- `{'module': 'backend.src.apps.strategies.api.scoring_router'}`
- `{'module': 'backend.src.apps.strategies.api.strategy_router'}`
- `{'module': 'backend.src.apps.strategies.api.strategy_template_router'}`
- `{'module': 'backend.src.apps.strategies.api.strategy_version_router', 'overrides': [{'router': 'strategy_version_protected_router', 'domain': 'Quant'}]}`

skip:

- `backend.src.apps.strategies.api.factor_schemas`

### system

routers:

- `{'module': 'backend.src.apps.system.api.base_data_router'}`
- `{'module': 'backend.src.apps.system.api.cache', 'overrides': [{'router': 'public_router', 'domain': 'Health'}, {'router': 'protected_router', 'prefix': '/api/v1/cache', 'domain': 'System'}]}`
- `{'module': 'backend.src.apps.system.api.dict_router'}`
- `{'module': 'backend.src.apps.system.api.easyxt'}`
- `{'module': 'backend.src.apps.system.api.health', 'overrides': [{'router': 'router', 'domain': 'Health'}]}`
- `{'module': 'backend.src.apps.system.api.log_viewer', 'overrides': [{'router': 'router', 'prefix': '/api/v1/log-viewer', 'domain': 'System'}]}`
- `{'module': 'backend.src.apps.system.api.logs_router', 'overrides': [{'router': 'logs_protected_router', 'domain': 'System'}]}`
- `{'module': 'backend.src.apps.system.api.metrics_router', 'overrides': [{'router': 'router', 'domain': 'System'}]}`
- `{'module': 'backend.src.apps.system.api.quant_bridge_router'}`
- `{'module': 'backend.src.apps.system.api.upload_router'}`

skip:

- `backend.src.apps.system.api.controllers`
- `backend.src.apps.system.api.easyxt.analysis`
- `backend.src.apps.system.api.easyxt.derivatives`
- `backend.src.apps.system.api.easyxt.financial`
- `backend.src.apps.system.api.easyxt.helpers`
- `backend.src.apps.system.api.easyxt.market`
- `backend.src.apps.system.api.easyxt.paper`
- `backend.src.apps.system.api.easyxt.trade`

### trading

routers:

- `{'module': 'backend.src.apps.trading.api.controllers'}`
- `{'module': 'backend.src.apps.trading.api.exchange_router'}`
- `{'module': 'backend.src.apps.trading.api.paper_trade_router'}`
- `{'module': 'backend.src.apps.trading.api.risk_manager_router'}`

### workflow

routers:

- `{'module': 'backend.src.apps.workflow.api.workflow_router'}`

skip:

- `backend.src.apps.workflow.api.node_registry_router`
