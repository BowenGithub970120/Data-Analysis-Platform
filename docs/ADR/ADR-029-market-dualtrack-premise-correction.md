# ADR-029: Market 双轨收敛前提纠正（端点非冗余 / 路径不对齐 / DDD 未分层）

## Status

Accepted

## Context

ADR-028 在起草时假设 legacy 轨道 `backend/routers/market/` 与 DDD 轨道 `backend/src/apps/market_data`、`backend/src/apps/market_insight` 是「同功能的新旧两版」，可经 strangler-fig **简单重定向**收敛（删 legacy → 前端自然落到 DDD 等价 handler）。2026-09-11 就「market 试点迁移」做端点级审计（AST 实测 + 两端 handler 逐行比对）后，该前提被**事实推翻**：

1. **路径不对齐（非同 URL）**
   - legacy `market_data_v2_router.py:58`：`market_product_router = APIRouter(prefix="/api/v1/market-data")`
   - DDD `market_price_controller.py:33`：`market_price_router = APIRouter(prefix="/api/v1/market-data/prices")`
   - 同名 `/products` 全路径分别为 `/api/v1/market-data/products` 与 `/api/v1/market-data/prices/products` —— 不同 URL，不能靠「删 legacy」自然收敛。

2. **端点非冗余（不同限界上下文）**
   - legacy `GET /products`（`market_data_v2_router.py:114`）参数含 `factoryNumber / warehouse / quantityMin / priceMin / location / category`，调 `backend.src.apps.market_data.infrastructure.market.ProductService`，返回产品主数据目录（`ProductListResponse`，含 `totalPages`）。
   - DDD `GET /products`（`market_price_controller.py:44`）参数含 `dataSource / skuCode / origin / feedingMode / productCategory`，调 `market_price_service.query_products`（`market_price_service.py:117`，docstring「分页查询产品列表」但过滤维度为 `sku_code / product_category / origin / feeding_mode`），挂在 `/prices` 下。
   - 两者过滤维度、底层服务/表、响应结构均不同 —— **等价性未验证且不可简单重定向**。把前端 `market-data.ts` 的 `/products` 调用改指 DDD 会破坏活跃的产品目录功能。

3. **DDD market 未分层（「干净目标层」不存在）**
   - `market_data` 796 端点散布于 `infrastructure/easyxt/*`、`infrastructure/market_sktime/*`、 `domain/*` 等 **63 个文件**；`api/` 仅 3 个干净控制器。
   - `market_insight` 555 端点**全在** `domain/config.py`(68) / `infrastructure/*`， `market_insight/api/` 目录**为空（零控制器）**。
   - strangler-fig 依赖的「DDD 干净 api 层」目前不存在。

4. **Legacy 仍被前端活跃调用（非死代码）**
   - `src/api/market/market-data.ts:86,134` 直打 `/api/v1/market-data/products` 等（legacy）；
   - `market-price.ts` → `/prices`、`macro-data.ts` → `/macro` 已切 DDD。
   - 前端处于**混调**状态：prices/macro 走 DDD，products/export/statistics 仍走 legacy。

## Decision

纠正 ADR-028 的收敛前提：**market 双轨不是「冗余旧版 → 干净新版」，而是两个不同功能集在各自 URL 空间并存。** 收敛策略调整为：

1. **不做「删 legacy 即收敛」假设**。每个 legacy 端点须先做**端点级领域映射** （确认 DDD 是否存在等价且同结构的 handler，含 URL、参数、响应 schema 三方比对）。
2. **先治本**：把 `market_insight` 555 端点（及 `market_data` 散布端点）抽进干净的 `api/` 层，使「DDD 目标」具备分层形态，之后收敛才有落点。此抽层工作量大，需单独排期，非 pilot 级。
3. **端点迁移受控步骤**：建等价 DDD handler（同 URL 或前端改线）→ 回归测试 → 再撤 legacy； **单端点单 PR**，不批量 big-bang。
4. **仅当**某 legacy 端点确认无前端/后端调用且 DDD 有等价物时，才可安全删除。

## Consequences

- ADR-028 的「market 为天然 pilot 候选」**降级**：需先做端点级映射审计，不能直接批量迁移。原拟的「单端点试点（legacy /products → DDD /prices/products 重定向）」经审计证伪，因两者不同源、不同结构、不同 URL。
- `market_insight/api` 抽层成为收敛**前置**，工作量需单独排期。
- 短期：双轨继续并存；跨模块门禁维持 `0 FAIL / 5 WARN`（ADR-027），**不强行收敛** 以免破坏产品目录等活跃功能。
- 长期：收敛按「先 DDD 分层 → 再端点级映射 → 单端点受控迁移」推进，全程可逆、可回归。
- 本 ADR 与 ADR-028 配套：ADR-028 保留双轨权威分类，本 ADR 纠正其迁移前提。
