# ADR-029A: legacy market 域端点级领域映射

- 状态：Accepted（映射表 + 试点迁移已完成）
- 日期：2026-09-12
- 关联：ADR-029（双轨收敛路线）、ADR-031
- 用途：ADR-029 第二步「端点级领域映射」的交付物，作为后续单端点受控迁移的执行清单

## 0. 已完成迁移（2026-09-12）

| 路由 | 端点数 | 去向 |
| --- | --- | --- |
| `market_insight_router.py` | 28 | `apps/market_insight/api/routers/`（第一步） |
| `market_insight_ws_router.py` | 1 | 同上 |
| `market_data_v2_router.py` | 11 | `apps/market_data/api/product_catalog_controller.py`（第二步试点，路径前缀不变） |

## 1. legacy `routers/market/` 剩余端点映射

### 1.1 `market_data_v2_router.py`（11 端点 → 已整体迁入 DDD，属产品目录子域）

全部为**产品目录（Product Catalog）**子域：产品 CRUD、字段去重、统计、聚合图表、CSV 导出。DDD market_data 现有 `prices`/`macro`/`symbol 行情` 三个 controller **均无对应功能**。注意假双轨：legacy `GET /products`（产品目录）≠ DDD `GET /prices/products`（综合价格查询，dataSource/feedingMode/skuCode 参数）；`/distinct-all`、`POST /batch-delete`、`DELETE /{id}` 同理——**不可互相重定向**（ADR-029 结论再次确认）。

### 1.2 `minerva_router.py`（5 端点，prefix `/api/v1/minerva-price`）→ C 类：非 market_data 域

| 端点          | 位置 | 建议去向                                                  |
| ------------- | ---- | --------------------------------------------------------- |
| POST /import  | :168 | 独立 `apps/minerva` 域，或 market_data 的 index-data 子域 |
| POST /refresh | :189 | 同上                                                      |
| GET /data     | :216 | 同上                                                      |
| GET /config   | :230 | 同上                                                      |
| POST /config  | :251 | 同上                                                      |

repository 已抽至 `backend/repositories/minerva_price_index_repository.py`，迁移成本低。

### 1.3 `realtime_router.py`（5 端点，prefix `/api/v1/realtime`）→ C 类：实时行情域

| 端点 | 位置 | 建议去向 |
| --- | --- | --- |
| POST /ticks/subscribe | :76 | 独立 `apps/realtime` 或 market_data 的 realtime 子域（含订阅态，不宜与快照端点合并） |
| POST /ticks/unsubscribe | :95 | 同上 |
| GET /ticks | :108 | 同上 |
| GET /ticks/batch | :147 | 同上 |
| GET /ticks/historical | :161 | 语义接近 DDD `/market-data/data/{symbol}`，若并入 market_data 可作为首个受控迁移候选 |

## 2. 收敛状态

- legacy `routers/market/` 仅剩 minerva + realtime 两个 C 类文件（10 端点），**无 A/B 类遗留**——market_data 域的"同功能新旧双轨"实际不存在，收敛 = 为 C 类定域 + 择机搬迁。
- 前端无需改动（所有已迁移端点路径不变）。
