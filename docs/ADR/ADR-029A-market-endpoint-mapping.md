# ADR-029A: legacy market 域端点级领域映射

- 状态：Accepted（映射表 + 全部迁移已完成，`routers/market/` 已清空删除）
- 日期：2026-09-12
- 关联：ADR-029（双轨收敛路线）、ADR-031
- 用途：ADR-029 第二步「端点级领域映射」的交付物，作为后续单端点受控迁移的执行清单

## 0. 已完成迁移（2026-09-12）

| 路由 | 端点数 | 去向 |
| --- | --- | --- |
| `market_insight_router.py` | 28 | `apps/market_insight/api/routers/`（第一步） |
| `market_insight_ws_router.py` | 1 | 同上 |
| `market_data_v2_router.py` | 11 | `apps/market_data/api/product_catalog_controller.py`（第二步试点，路径前缀不变） |
| `minerva_router.py` | 5 | `apps/market_data/api/minerva_index_controller.py`（定域 market_data index 子域，prefix `/api/v1/minerva-price` 内联） |
| `realtime_router.py` | 5 | `apps/market_data/api/realtime_controller.py`（定域 market_data realtime 子域，沿用 ENABLE_MOCK_REALTIME 开关门控） |

**`backend/routers/market/` 目录已删除。** legacy 路由域仅剩永久保留的 beef + sktime。

## 1. 端点映射明细（存档）

### 1.1 `market_data_v2_router.py`（11 端点 → 产品目录子域）

全部为**产品目录（Product Catalog）**子域：产品 CRUD、字段去重、统计、聚合图表、CSV 导出。DDD market_data 现有 `prices`/`macro`/`symbol 行情` 三个 controller **均无对应功能**。注意假双轨：legacy `GET /products`（产品目录）≠ DDD `GET /prices/products`（综合价格查询，dataSource/feedingMode/skuCode 参数）；`/distinct-all`、`POST /batch-delete`、`DELETE /{id}` 同理——**不可互相重定向**（ADR-029 结论再次确认）。

### 1.2 `minerva_router.py`（5 端点）→ 定域 market_data（index 子域）

决策：不建独立 `apps/minerva`——5 个端点围绕 `minerva_price_index` 一张表做导入/刷新/查询/配置，与 macro 品类 controller 同构；repository 已独立（`backend/repositories/minerva_price_index_repository.py`）。**升格独立域触发条件**：minerva 长出自有建模/预测逻辑（像 market_insight）时再拆。

### 1.3 `realtime_router.py`（5 端点）→ 定域 market_data（realtime 子域）

决策：不建独立 `apps/realtime`——本质是行情数据的实时面（订阅态 + 快照 + 历史），数据源与 market_data DataAPI 同源；订阅态在 controller 内内存态隔离，注册仍走 `ENABLE_MOCK_REALTIME` 门控。`GET /ticks/historical` 与 DDD `/market-data/data/{symbol}` 语义重叠，为后续去重评估候选。**升格独立域触发条件**：websocket 多端推送/多租户订阅，或 easyxt 实时盘口成规模时再拆。

## 2. 收敛状态（收官）

- legacy `routers/market/` 已删除；registry `_SKIP_MODULES`/`_LEGACY_ROUTER_MODULES`/`_ROUTER_OVERRIDES` 中 market 条目全部清理。
- 域标签变化：minerva/realtime 由 "Market" → "MarketData"（`_infer_domain` 按 apps 路径推断），监控/日志按域聚合时注意此变更。
- 前端无需改动（所有已迁移端点路径不变）。
- 后续长期项：前端混调 legacy 路径的渐进替换（beef/sktime 永久保留域除外）。
