# ADR-053: performance 归属收口（完成 ADR-032 过渡态）

## Status

Accepted（2026-10-25，Q0-1 已执行第一部分）

> **与既有规划的关系**：本 ADR 是审查报告四篇决策草案的第三篇。ADR-032（2026-09-12）把 performance 域迁入 DDD 时建了"过渡骨架"app；本 ADR 终结其 API 面的双注册与假数据面，服务物理迁移排期 Q1-x。

## Context

`/api/v1/performance` 被两个 app **双注册**（`backend/src/bootstrap/router_registry.py:174` performance app + `:184` backtest app，`backtest/app.yaml` 同列），且两者端点集不同：

- `backtest/api/performance_router.py`（239 行）：`GET /summary`、`POST /compare`、`GET /factors`、`POST /attribution` 四个端点**全部返回硬编码假数据**（`total_return: 0.152`、假资金曲线、假因子 IC）——直接违反项目数据治理红线（禁止臆造数据，缺失值诚实显示 NaN/空）。
- `performance/api/performance_router.py`（140 行）：`POST /report|rolling|factor-exposure|capacity|round-trip|attribution|metrics` 七个端点委托真实 `PerformanceService`。

两个具体危害（2026-10-25 核查）：

1. **路径碰撞 + 影子覆盖**：`POST /attribution` 两边都有；manifest 按 app 名字母序装配（`backtest` < `performance`），backtest 的假数据路由先注册胜出——**真实归因分析被假数据端点影子覆盖**，调用方拿到假归因。
2. **前端调用面核查**：`src/` 内 `/api/v1/performance/*` 仅 `/report` 被真实调用（`QuantTearSheetPanel.vue`、`useTearSheetReport.ts`），由 performance app 服务；mock 四端点前端零调用——删除无消费方。

另：`backtest/tests/test_api_contract.py:32` 断言了 mock 端点（`/api/v1/performance/summary` 信封契约），随删除同步修订——契约测试捕获到这次删除，证明其在工作。

## Decision

1. **删除 `backtest/api/performance_router.py`**（假数据面）。同步：`router_registry.py` `_DDD_ROUTER_MODULES` 移除该条目；`generate_app_manifest.py` 重生 `backtest/app.yaml`；`contract_inventory.py` 重生 `docs/contract-inventory.md`；backtest 契约测试删除 `/api/v1/performance/summary` 断言并下调路由数基线至实测值。
2. **`/api/v1/performance` 单点归属 performance app**（break_even / performance / report 三路由）。
3. **先止损、后搬家**：performance 三服务（`performance_service.py` 184 行 / `report_exporter.py` 148 行 / `break_even_service.py` 208 行 + `break_even_repository.py` 276 行）物理迁入 `performance/infrastructure/` 排期 Q1-x（迁移前先审计 backtest 内部对这三个服务的自有消费，有则经 `shared/metrics` 或 api/ 公共面引用）。本期只消双注册与假数据面——它是零消费方的纯风险，不需要等搬家完成就能删。
4. **不重命名 URL 前缀**：前端 20 个 api 文件 + e2e 全量联动，收益不抵成本；BC 归属用地图书（ADR-051）与 CODEOWNERS 表达，不用 URL 表达。

## Consequences

- **正面**：假数据端点下线（数据治理红线复位）；`/attribution` 影子覆盖坑修复；`/api/v1/performance` 单注册可导航；ADR-032 过渡态的 API 面部分终结；backtest 业务能力种类 6→5。
- **负面**：删端点属于 API 面收缩——若存在未发现的消费方（如手工调用、外部脚本），会 404。缓解：删除前全仓 grep（路由/测试/文档/前端）零消费方，已实证。
- **绩效数值口径零变化**：mock 端点无人消费，真实绩效链路（performance app 七端点）未动。
- **可逆性**：纯删除 + 清单再生，`git revert` 即回；无数据迁移。
