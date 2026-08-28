# Global Cattle 采集控制台海运源一键采集打通（修复报告）

**日期**：2026-08-28 **工作流**：工作流 1（代码审查 + 修复） **参与成员**：Cody（代码审查师，本环境子代理不可用，由主理人代行）/ Archi（架构，主理人代行）/ 主理人甄宇航

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：采集控制台 5 个海运运价卡片（scfi / ccfi / cicfi / bdi / bdti）在 DDD 模式下点击「开始采集」实际请求 `POST /api/v1/cattle-global/fetch/{key}`，而后端 cattle-global 的 `COLLECTOR_REGISTRY` 不含海运源 → 必 500。已修复为调用真实路由 `POST /api/v1/cattle-global/shipping/crawl/{key}`。
- 严重度分布：🔴严重 1 项（5 卡全坏，同源） / 🟡中 1 项 / 🟢低 1 项
- 阻塞 / 非阻塞：非阻塞 —— 纯前端路由分支修正，后端 shipping 模块与 `/crawl/{source}` 端点已存在且经 `COLLECTOR_REGISTRY` 校验可用。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                           |
| ---------- | ------------------------------------------------------------------------------ |
| 整体评级   | 🟢 通过                                                                        |
| 阻塞项数量 | 0                                                                              |
| 关键行动项 | 1 条（提交修复）                                                               |
| 建议下一步 | fetch-all 全量采集同步纳入海运；采集控制台海运卡状态轮询接入 shipping 状态端点 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 正确性 / 路由 | `src/views/system/crawler-console/components/CattleGlobalCard.vue:316` | DDD 模式下点击海运卡 → `startCGDDDFetch(props.config.key)` → `POST /fetch/scfi`（等）。cattle-global 的 `COLLECTOR_REGISTRY` 无 `scfi/ccfi/cicfi/bdi/bdti`（海运是独立模块）→ 后端抛 "Unknown data source" / 500。5 张卡全部点击必失败。 | 当 `props.config.key` 属 `SHIPPING_SCRIPT_KEYS` 时改调 `startShippingCrawl(key)` → `POST /shipping/crawl/{key}`。 | 主理人（代 Cody） |
| 2 | 🟡中 | 一致性 / 死映射 | `src/api/system/cattle-global-scripts.ts:76-80` | `SCRIPT_KEY_TO_SOURCE` 把 5 个海运卡映射为 `'shipping'` 中间源。非 DDD 分支经 `startCattleGlobalScript` 也会走 `POST /fetch/shipping`（同样无 collector → 失败）。`'shipping'` 是个不存在于任何 registry 的虚源。 | 删除 `'shipping'` 中间源映射，新增 `SHIPPING_SCRIPT_KEYS` 集合显式标识，并在 `startCattleGlobalScript` 中分支路由到 `startShippingCrawl`。 | 主理人（代 Cody） |
| 3 | 🟢低 | 健壮性 | `src/views/system/crawler-console/components/CattleGlobalCard.vue:339` | 海运卡 stop 走 `stopCGDDDFetch(key)` → `POST /stop/{key}`，后端无对应端点（shipping 采集为同步端点，`trigger_crawl` 内直接 `collector._fetch_external` 返回，无异步任务可停）→ 点击停止会 404/报错。 | 海运卡 stop 识别为同步任务，给出「无需停止」提示，不再请求不存在的 stop 端点。 | 主理人（代 Cody） |

## 🏗️ 架构影响评估

- **无架构变更**：仅前端路由分支修正。后端 shipping 子模块（`backend/.../cattle_global/shipping/`）与 `POST /api/v1/cattle-global/shipping/crawl/{source}` 端点（`router.py:212` `trigger_crawl`）早已存在，且以 `COLLECTOR_REGISTRY` 校验 `source ∈ {scfi, ccfi, cicfi, bdi, bdti}`（与 `scheduler.py:931` `_shipping_sources` 一致）。
- 新增 `startShippingCrawl()` 复用既有 `fetchCGDDDJSON`（`CG_DDD_BASE = '/api/v1/cattle-global'`），路径 `/shipping/crawl/{key}` 自然解析为完整 shipping 路由，与现有 `src/api/market/shipping.ts` 的 `triggerCrawl` 同源、同契约。
- 命名红线遵守：`SHIPPING_SCRIPT_KEYS` 与既有 `AGGREGATE_SCRIPT_KEYS` 风格一致；未改动后端、未引入新源名。

## 🧪 测试覆盖评估

- `vitest` `src/api/system/__tests__/system-api.test.ts`：更新断言 —— `SCRIPT_KEY_TO_SOURCE.scfi` 不再为 `'shipping'`（改为 `undefined`），`SHIPPING_SCRIPT_KEYS.has('scfi'|'ccfi'|'cicfi'|'bdi'|'bdti')` 全部为 `true`。本次相关用例 **通过**（同文件 102 用例通过）。
- `vue-tsc --noEmit`：0 类型错误（全量）。
- `eslint`（改动 4 文件）：0 错误（prettier 自动修复 1 处格式）。
- ⚠️ 预存无关失败：同文件 `fetchAllPermissions`（权限 IAM 回退 mock，line 1011）1 例失败，**与本修复无关**（权限逻辑、mock 状态，隔离运行亦失败），需另立项排查。

---

## ✅ 行动清单（按优先级排序，至少 3 条具体可执行项）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 提交本修复（前端路由修正 + 测试断言更新） | 主理人 | P0 | 2026-08-28 |
| 2 | `fetch-all` 全量采集同步纳入海运：后端在 `fetch-all` 遍历中补 shipping 5 源（调用各自 `trigger_crawl`），使「一键全量」也能抓海运 | 后端（Rex 跟进） | P2 | 待排期 |
| 3 | 采集控制台海运卡状态轮询改用 shipping 状态端点：当前 DDD 状态按 `key` 查 `cattle-global /sources/{key}`，海运 key 不在其中 → 状态显示「—」。建议接入 shipping 状态或对该卡隐藏状态区 | 前端（Tessa 跟进） | P2 | 待排期 |

---

## ⚠️ 待完善 / 已知局限

- **fetch-all 不含海运**：本修复只打通单卡按钮。`fetch-all`（run_all / acquire_all）遍历 cattle-global 源集合，不含海运；「全量采集」仍抓不到海运运价（需后端把 shipping 接入 fetch-all，见行动项 2）。
- **海运卡 DDD 状态显示为空**：卡片 `dddStatus` 由父级按 `key` 向 `cattle-global /sources/{key}` 取，海运 key 不在其中 → 上次采集时间/进度显示「—」（非崩溃，仅显示缺失）。见行动项 3。
- **预存失败测试**：`fetchAllPermissions` 权限 IAM 回退用例失败，与本修复无因果，需单独排查（疑似 mock 状态/环境依赖）。

---

## 📚 数据来源 & 成员产出索引

- 主理人（代 Cody）审查与修复产出：前端 4 文件改动（`cattle-global-ddd.ts` 新增 `startShippingCrawl`；`cattle-global-scripts.ts` 删除 `'shipping'` 死映射 + 新增 `SHIPPING_SCRIPT_KEYS` + `startCattleGlobalScript` 分支；`CattleGlobalCard.vue` start/stop 海运分支；`system-api.test.ts` 断言更新）。
- 后端证据（未改动，仅核对）：`backend/src/apps/crawler/cattle_global/shipping/api/router.py:212` `trigger_crawl`（`POST /crawl/{source}`，`COLLECTOR_REGISTRY` 校验）；`backend/.../crawlers/scheduler.py:931` `_shipping_sources = {"cicfi","scfi","ccfi","bdi","bdti"}`。
- 前端既有契约：`src/api/market/shipping.ts:137` `triggerCrawl(source)`（`POST /crawl/{source}`），与本次新增 `startShippingCrawl` 同源同路由。
- 排查背景：`deliverables/automation/cattle-global-fetch-broken-2026-08-28.md`（P0 修复建议 A：前端显式指向真实 shipping 路由）。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
