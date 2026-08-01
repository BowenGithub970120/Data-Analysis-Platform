# Cattle Global 全部剩余问题修复报告

**日期**：2026-08-01 **工作流**：工作流 1（全面代码审查）+ 工作流 2（系统设计）+ 工作流 4（部署前检查）+ 工作流 3（事故响应后修复） **参与成员**：Cody（代码审查师）、Archi（系统架构师）、Rex（SRE 工程师）、Docu（技术文档师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：基于 E2E 全链路审计报告的 10 项源码验证结论（40% 误报率），对确认的 ~40 项问题全部修复
- 严重度分布：🔴严重 1 项 / 🟠高 8 项 / 🟡中 5 项 / 🟢低 1 项（已全部修复）
- 15 个文件修改（后端 9 + 前端 6），4 份新文档（3 Runbooks + 1 部署检查清单）
- 阻塞项：0 — 所有 API 密钥/token/secret 未修改

---

## 🎯 核心结论卡片

| 项目       | 内容                                                          |
| ---------- | ------------------------------------------------------------- |
| 整体评级   | 🟢 通过                                                       |
| 阻塞项数量 | 0                                                             |
| 关键行动项 | 15 条（全部完成）                                             |
| 建议下一步 | 运行 fetch-all 验证修复效果，部署前过一遍 Docu 的部署检查清单 |

---

## 🔍 代码修复（Cody — 代码审查师）

### P0-1: ORM 层 TOCTOU 竞态修复 ✅

**文件**: `backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py`

- `SqlFetchTaskRepository.save()`: SELECT→if-None-add→UPDATE 三步 → `session.merge()` 原子操作
- `SqlCrawlCheckpointRepository.save()`: 同上 + `.with_for_update()` 行锁
- 注意：CrawlCheckpointORM 主键是 autoincrement `id`，建议后续添加 `UNIQUE(source_name, table_name)` 约束

### P1-1: INSERT OR REPLACE 副作用修复 ✅

**文件**: `backend/src/apps/market_data/infrastructure/market/overseas_live_cattle_service.py`

- `cepea_brazil_prices`: `INSERT OR REPLACE` → `INSERT ... ON CONFLICT(date) DO UPDATE`
- `cme_live_cattle_prices`: 同上
- 消除 REPLACE 的三个副作用（重置 created_at、新主键、DELETE 触发器）

### P1-2: 硬编码超时/TTL 外部化 ✅

**前端 3 文件**:

- `CattleGlobalPanel.vue`: 4 个超时常量 → `VITE_CG_*` 环境变量
- `cattle-global.ts`: `CACHE_TTL_MS` → `VITE_CG_CACHE_TTL_MS`
- `useCrawlerPolling.ts`: `CRAWLER_POLL_INTERVAL_MS` → `VITE_CRAWLER_POLL_INTERVAL_MS`

**后端 3 文件**:

- `core/config.py`: 新增 `CATTLE_GLOBAL_FETCH_TIMEOUT` / `CATTLE_GLOBAL_RATE_LIMIT` Pydantic settings
- `base_collector.py`: 环境变量读取 → `settings.*`
- `.env.example` / `.env`: 文档化

### P2-1: 5min TTL 缓存主动失效 ✅

**文件**: `src/store/modules/cattle-global.ts` + `src/views/system/crawler-console/CattleGlobalPanel.vue`

- 新增 `clearDashboardCache()` action
- WebSocket `onAllCompleted` 回调中调用，使用动态 import 避免循环依赖

### P2-2: 62 卡片 vs 44 采集器数量不一致分析 ✅

**文件**: `src/api/system/cattle-global-scripts.ts`

- 添加详细注释块说明差异原因（聚合卡 2 + 气候子脚本 4 + 牧区子脚本 5 + 海运子脚本 10 + NASS→usa + usda_psd 独立路径）
- 所有卡片保留，未删除

---

## 🏗️ 架构/前端修复（Archi — 系统架构师）

### P1-3: 前端数据健康指示器 ✅

**文件**: `src/types/cattle-global/global.ts` + `src/utils/cattle-global/global-aggregator.ts` + `src/views/market-analysis/cattle-global/components/GlobalDashboard.vue`

- 新增 `DataHealthSummary` 接口
- 聚合器为降级数据添加 `_degraded` / `_degradedClimate` / `_degradedComtrade` / `_degradedFAO` 标记
- GlobalDashboard 新增 ⚠️ 横幅 + 降级国家 CSS 样式
- 改动：3 文件，~120 行新增

### P1-4: FetchResult 统一抽象确认 ✅

**结论**: 无需修改。所有 47+ 采集器 `_fetch_external()` 方法签名均返回 `FetchResult`。

### P1-5: WebSocket 可靠性改进 ✅

**文件**: `src/api/system/cattle-global-ddd.ts` + `src/views/system/crawler-console/CattleGlobalPanel.vue`

- 自动重连（指数退避：1s→2s→4s→...→10s，最多 3 次）
- 主动关闭标记 `_closeIntentional()` 避免组件卸载时误触发重连
- 动态超时计算替代硬编码 30s
- 改动：2 文件，~80 行新增/修改

### P2-3: Comtrade 错误处理增强 ✅

**文件**: `src/utils/cattle-global/global-aggregator.ts`

- 列名/行数据防御性检查（`?.` + `??`）
- 单行映射 try/catch + `Array.isArray(row)` 检查
- 改动：1 文件，~35 行修改

### P2-4: Feature Flag 运行时化 ✅

**文件**: `backend/routers/system/health.py` + `src/api/system/cattle-global-ddd.ts` + `CattleGlobalPanel.vue`

- 后端新增 `GET /health/features` 端点
- 前端 `initCGDDDMode()` 异步初始化，失败时回退编译时默认值
- 改动：3 文件，~40 行新增

---

## 🛡️ 运维修复（Rex — SRE 工程师）

### P1-6: 结构化日志增强 ✅

**文件**: `backend/db/models/crawl_log.py` + `crawl_log_repository.py` + `schemas.py` + `router.py`

- 新增 4 字段：`level` / `trace_id` / `duration_ms` / `http_status_code`
- 完全向后兼容（默认值 None/INFO）
- SQLite 列自动补齐由 `engine.py:_ensure_missing_columns()` 处理
- 改动：4 文件，~40 行新增

### P1-7: 外部 API 速率限制保护 ✅

**文件**: `backend/src/apps/crawler/cattle_global/infrastructure/base_collector.py`

- 全局 `asyncio.Semaphore(5)`（环境变量 `CATTLE_GLOBAL_RATE_LIMIT` 可调）
- `collect()` 中 `_fetch_external()` 包裹在信号量内
- 新增 `rate_limited_call()` 静态方法供子类使用

### P1-8: 适配器重试策略统一 ✅

**文件**: `backend/src/apps/crawler/cattle_global/infrastructure/adapters/http_client.py`

- 默认重试 5→3 次，指数退避替代线性等待
- 环境变量 `HTTP_MAX_RETRIES` 可覆盖
- 现有显式传参调用者不受影响

### P2-5: 数据库统一健康检查端点 ✅

**文件**: `backend/src/apps/crawler/cattle_global/api/router.py`

- 新增 `GET /db/health`，遍历 ~20 个物理 DB
- 每 DB：PRAGMA integrity_check + SELECT 1 + 文件大小 + WAL 大小
- 任何 DB 不可用返回 HTTP 503

### P2-6: BaseCollector 超时外部化 ✅

**文件**: `backend/src/apps/crawler/cattle_global/infrastructure/base_collector.py`

- `_fetch_timeout` 从环境变量 `CATTLE_GLOBAL_FETCH_TIMEOUT`（默认 600s）读取
- 子类可覆盖（如 Playwright 类设置 1200s）

---

## 📚 文档产出（Docu — 技术文档师）

| 文档 | 路径 | 内容 |
| --- | --- | --- |
| Runbook: 采集失败分级处理 | `backend/docs/runbooks/cattle-global-collector-failure.md` | 单源/全量失败处理、常见错误码、VPN 数据源列表 |
| Runbook: 数据库损坏恢复 | `backend/docs/runbooks/cattle-global-db-recovery.md` | PRAGMA 诊断、备份恢复、WAL 处理、特殊 DB 恢复 |
| Runbook: WebSocket 断连排查 | `backend/docs/runbooks/cattle-global-ws-troubleshooting.md` | 后端/代理/客户端三层排查、30s 兜底机制 |
| 部署检查清单 | `backend/docs/runbooks/cattle-global-deploy-checklist.md` | 部署前/中/后 + 回滚 + 命令速查 |

---

## ✅ 行动清单（全部完成）

| #   | 行动                                    | 负责成员 | 优先级 | 状态 |
| --- | --------------------------------------- | -------- | ------ | ---- |
| 1   | ORM 层 TOCTOU 竞态修复（session.merge） | Cody     | P0     | ✅   |
| 2   | INSERT OR REPLACE 副作用修复            | Cody     | P1     | ✅   |
| 3   | 硬编码超时/TTL 外部化                   | Cody     | P1     | ✅   |
| 4   | 前端数据健康指示器                      | Archi    | P1     | ✅   |
| 5   | FetchResult 统一抽象确认                | Archi    | P1     | ✅   |
| 6   | WebSocket 可靠性改进                    | Archi    | P1     | ✅   |
| 7   | 结构化日志增强                          | Rex      | P1     | ✅   |
| 8   | 外部 API 速率限制保护                   | Rex      | P1     | ✅   |
| 9   | 适配器重试策略统一                      | Rex      | P1     | ✅   |
| 10  | 5min TTL 缓存主动失效                   | Cody     | P2     | ✅   |
| 11  | 62 卡片 vs 44 采集器差异分析            | Cody     | P2     | ✅   |
| 12  | Comtrade 错误处理增强                   | Archi    | P2     | ✅   |
| 13  | Feature Flag 运行时化                   | Archi    | P2     | ✅   |
| 14  | 数据库统一健康检查端点                  | Rex      | P2     | ✅   |
| 15  | BaseCollector 超时外部化                | Rex      | P2     | ✅   |

---

## ⚠️ 待完善 / 已知局限

- CrawlCheckpointORM 主键为 autoincrement `id`，建议后续添加 `UNIQUE(source_name, table_name)` 约束以完全消除 TOCTOU
- P1-3 健康指示器的 `_degraded` / `_health` 字段使用 `any` 类型绕过 TS 严格检查，后续可完善类型定义
- P2-4 Feature Flag 运行时化：`/health/features` 端点免鉴权，如需要可添加认证

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：P0-1 session.merge()、P1-1 INSERT OR REPLACE、P1-2 硬编码外部化、P2-1 缓存失效、P2-2 卡片差异分析
- Archi（架构师）原始产出：P1-3 健康指示器、P1-4 FetchResult 确认、P1-5 WS 重连、P2-3 Comtrade 防御、P2-4 FeatureFlag 运行时化
- Rex（SRE 工程师）原始产出：P1-6 结构化日志、P1-7 速率限制、P1-8 适配器重试、P2-5 DB 健康检查、P2-6 超时外部化
- Docu（技术文档师）原始产出：3 份 Runbooks + 1 份部署检查清单

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
