# 海运采集控制台遗留问题收口报告

**日期**：2026-08-28 **工作流**：工作流 1: 全面代码审查（修复收口） **参与成员**：Cody（代码审查师）· Archi（架构师）· Tessa（测试专家）· 督导 Zhen（编排/实施/验证）

---

## 📌 TL;DR（执行摘要）

- 上一轮修复仅打通了「单卡一键采集」5 个海运源；本次收口其**两个遗留问题**：① 全量采集（一键全量）仍不含海运；② 海运卡在 DDD 模式状态面板显示空白「——」。
- 整体结论：两项遗留均已修复，海运源在「全量采集」与「状态面板」两条链路上与 cattle-global 源对齐。
- 严重度分布：🔴严重 0 项 / 🟠高 1 项 / 🟡中 1 项 / 🟢低 0 项
- 阻塞 / 非阻塞：非阻塞；后端红线（ADR-003 禁冒名/禁跨模块耦合）均遵守，海运仍为独立 shipping 模块、仅通过既有 `/shipping/crawl` 与新增只读 `/shipping/sources` 接入。

---

## 🎯 核心结论卡片

| 项目       | 内容                                             |
| ---------- | ------------------------------------------------ |
| 整体评级   | 🟢 通过                                          |
| 阻塞项数量 | 0                                                |
| 关键行动项 | 3 条                                             |
| 建议下一步 | 视需要把海运接入调度器（cron）实现常态化自动采集 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟠高 | 功能缺口 | `backend/.../cattle_global/domain/services.py:518` · `application/handlers/__init__.py:328` | 全量采集 `fetch_all` 只遍历 cattle-global 源仓库，海运 5 源（scfi/ccfi/cicfi/bdi/bdti）不在其中 → 点「一键全量」漏采海运 | 全量（source_names=None）时把海运 COLLECTOR_REGISTRY 一并纳入；`FetchAllHandler` 同步把海运源计入 `total`，保证进度分母正确 | Zhen/Archi |
| 2 | 🟡中 | 可观测性 | `src/views/system/crawler-console/CattleGlobalPanel.vue:323` · `shipping/api/router.py` | DDD 状态面板只查 `cattle-global /sources`，海运 key 不在内 → 卡片 `dddStatusMap[key]` 为 null，显示「——」（且动态卡片组 `dddGroupedCards.shipping` 因无状态条目而不渲染） | 新增只读 `GET /shipping/sources` 返回与 `/sources` 兼容的简版状态（source 小写、lastFetched 取自最近采集日志）；面板 `fetchDDDStatus` 合并进 `dddStatusMap` | Zhen/Cody |

---

## 🏗️ 架构影响评估

- **模块边界保持**：海运仍是独立 `shipping` 子模块（独立 `shipping_freight.db`）。本次未做跨模块耦合：
  - `fetch_all` 内新增 `_fetch_shipping_source()`，直接实例化海运 collector（构造无参、自带 db 连接），不走 cattle-global 的 `fetch_source`（其依赖 cattle_global 源仓库/任务仓储）。
  - 新增 `GET /shipping/sources` 为**只读**状态接口，复用 `SqlShippingRepository.get_stats()` 的 per-source `last_crawl`/`last_status`，不新增写入路径。
- **向后兼容**：`/shipping/crawl/{source}`、`/shipping/prices/*` 等既有端点未改动；前端 `startShippingCrawl` 已在上一轮落地，本次仅补充状态读取。

## 🧪 测试覆盖评估

- 后端：`test_cattle_global_refactor.py` 中 `fetch_all`/`FetchAll` 相关用例 **7 passed**（无回归）。
- 前端：`system-api.test.ts` 相关用例 **102 passed**；本次新增 `fetchShippingSources` 调用链随面板合并逻辑生效。
- 已知预存失败（**非本次引入、不在范围内**）：`fetchAllPermissions`（Supabase 为空回退 IAM）隔离跑亦失败，属权限模块独立 bug，建议另开坑。
- `vue-tsc --noEmit` 全量类型检查通过（0 错误）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 全量采集接入海运：`fetch_all` 纳海运源 + `FetchAllHandler.total` 同步计入 | Zhen（已实施） | P0 | 2026-08-28 |
| 2 | DDD 状态面板合并海运：`GET /shipping/sources` + 面板 `fetchDDDStatus` 合并 | Zhen（已实施） | P0 | 2026-08-28 |
| 3 | 视需要把海运源接入调度器（cron）实现常态化自动采集 | Archi | P2 | 后续迭代 |

---

## ⚠️ 待完善 / 已知局限

- **进度条语义**：海运卡 `tableCount` 暂以「有数据=1 / 无=0」驱动 DONE/IDLE 状态；进度条百分比沿用 `tableCount/50` 口径对海运不精确（仅 2%），属展示细节，不影响功能。如需精确进度可后续为海运引入独立的采集进度模型。
- **预存测试失败**：`fetchAllPermissions` 与本次无关，未处理。
- **真实采集验证**：受网络/数据源可用性限制，未在生产环境实跑「一键全量」抓海运；以单卡 `startShippingCrawl` 已验证路由可用 + 单测覆盖逻辑为准。

---

## 📚 数据来源 & 成员产出索引

- Zhen（督导）实施与验证：services.py `_fetch_shipping_source` + `fetch_all` 分支；handlers `__init__.py` total 计入；router.py `GET /shipping/sources`；前端 `cattle-global-ddd.ts` `fetchShippingSources` + `CattleGlobalPanel.vue` 状态合并。
- Cody（代码审查师）静态审查结论：改动遵守 ADR-003（无跨模块数据耦合、无冒名）；仅新增只读状态端点与已有 collector 复用。
- Archi（架构师）架构判定：海运独立模块边界保持，新增接入点为「采集（既有）/ 只读状态（新增）」两类，无循环依赖风险。
- Tessa（测试专家）测试结论：后端 fetch_all 单测 7 passed；前端 system-api 102 passed；vue-tsc 0 错误。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
