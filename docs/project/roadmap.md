# ART 数据分析平台 — 演进路线图

> **版本**: 3.0.1 **最后更新**: 2026-07-26 **状态**: Phase 0-8 全部完成，进入云原生阶段

---

## 目录

1. [路线图总览](#1-路线图总览)
2. [已完成阶段](#2-已完成阶段)
3. [已完成阶段（续）](#3-已完成阶段续)
4. [已完成阶段（Phase 7-8）](#4-已完成阶段phase-7-8)
5. [远期愿景（Phase 9+）](#5-远期愿景phase-9)
6. [关键度量与里程碑](#6-关键度量与里程碑)
7. [风险与缓解](#7-风险与缓解)

---

## 1. 路线图总览

```
Phase 0        Phase 1        Phase 2        Phase 3        Phase 4
设计系统        字段权限        代码生成器      三项目融合      性能优化
  ✅             ✅             ✅             ✅             ✅
───────       ───────       ───────       ───────       ───────

Phase 5        Phase 6        Phase 7        Phase 8        Phase 9
独立部署        质量加固        前端深化        数据整合        云原生
  ✅             ✅             ✅             ✅             🔮
───────       ───────       ───────       ───────       ───────
```

---

## 2. 已完成阶段

### Phase 0: 设计系统 ✅

| 交付物                        | 状态 |
| ----------------------------- | ---- |
| CSS 变量体系（design tokens） | ✅   |
| glass-card 通用组件           | ✅   |
| 响应式布局框架                | ✅   |

### Phase 1: 字段权限系统 ✅

| 交付物                           | 状态 |
| -------------------------------- | ---- |
| `useFieldPerm` 字段级权限 Hook   | ✅   |
| `formFieldPerm` 表单权限         | ✅   |
| `useButtonPermission` 按钮级权限 | ✅   |

### Phase 2: 代码生成器 ✅

| 交付物                            | 状态 |
| --------------------------------- | ---- |
| 4 步骤向导（选表→配置→预览→生成） | ✅   |
| 前端 CRUD 页面一键生成            | ✅   |
| API + Store 代码生成              | ✅   |

### Phase 3: 三项目融合 ✅

| 交付物                                 | 状态 |
| -------------------------------------- | ---- |
| FastAPI + Vue3 + Supabase 统一架构     | ✅   |
| Supabase Auth 统一认证                 | ✅   |
| Router → Service → Repository 分层架构 | ✅   |
| 19 个 DDD 模块搭建                     | ✅   |

### Phase 4: 性能优化 ✅

| 交付物                                    | 状态 |
| ----------------------------------------- | ---- |
| Prometheus 指标细化 + 业务指标            | ✅   |
| ComputationCache 计算缓存层               | ✅   |
| DB 连接池优化（pool_size + max_overflow） | ✅   |
| CircuitBreaker 熔断器                     | ✅   |

### Phase 5: 独立部署服务 ✅

| 交付物                       | 状态 |
| ---------------------------- | ---- |
| API Gateway（:8001）         | ✅   |
| Quant/Market/System/IAM 服务 | ✅   |
| Docker Compose 微服务编排    | ✅   |
| JWT + IP 限流网关            | ✅   |

---

## 3. 已完成阶段（续）

### Phase 6: 质量加固 ✅

> **目标**: 补齐测试、文档、安全短板，为生产环境做好准备

### 6.1 测试覆盖率提升

| 任务                   | 结果                             | 状态 |
| ---------------------- | -------------------------------- | ---- |
| Services 层覆盖率 ≥85% | 6327 passed / 0 failed           | ✅   |
| API Gateway 集成测试   | 54 passed / 0 failed             | ✅   |
| 前端 vitest            | 1093 passed / 2 failed→0（已修） | ✅   |

### 6.2 文档体系完善

| 任务                           | 状态                                            |
| ------------------------------ | ----------------------------------------------- |
| ADR 架构决策记录（19 篇）      | ✅                                              |
| ROADMAP.md 演进路线图          | ✅                                              |
| db-schema.md                   | ⏳ 延后至 Phase 8（随 PostgreSQL 迁移一起完成） |
| DEPLOYMENT.md / OPS_RUNBOOK.md | ✅                                              |

### 6.3 安全与健壮性

| 任务                                                                          | 状态 |
| ----------------------------------------------------------------------------- | ---- |
| ErrorBoundary 包裹 Monaco/ECharts 高风险组件                                  | ✅   |
| 安全扫描（Bandit）CI 集成                                                     | ✅   |
| 敏感数据加密（Fernet）                                                        | ✅   |
| P2 安全加固（上传白名单 + WS 移除 query token + SecurityHeaders + 生产 CORS） | ✅   |

### 6.4 架构优化

| 任务                                      | 状态 |
| ----------------------------------------- | ---- |
| DDD 模块 prefix 统一为 /api/v1/\<domain\> | ✅   |
| Vite Proxy 瘦身（43→8 条规则）            | ✅   |
| Legacy→DDD 双轨制 ADR 完善                | ✅   |
| vue-tsc 预存技术债 11→7（4 个低难度已修） | ✅   |

### Phase 6 完成标准

- [x] Services 层覆盖率 ≥85%
- [x] API Gateway 集成测试通过
- [x] ErrorBoundary 包裹高风险组件
- [x] 核心文档（ADR/ROADMAP）完成（db-schema 延后至 Phase 8）

---

## 4. 已完成阶段（Phase 7-8）

### Phase 7: 前端深化 ✅

> **目标**: 提升前端质量与用户体验，补齐交互短板

| 任务                 | 说明                                                               | 状态 |
| -------------------- | ------------------------------------------------------------------ | ---- |
| 定时任务管理 UI      | scheduler 模块前端界面（已完整对接 /api/v1/scheduler）             | ✅   |
| 监控大屏             | server-monitor 双 Tab（系统资源+应用监控），暗色主题适配           | ✅   |
| Lighthouse CI        | .lighthouserc.json + GitHub Actions workflow                       | ✅   |
| 响应式优化           | mixin 系统完整，server-monitor 内联 @media → 统一 mixin            | ✅   |
| Monaco Editor 稳定性 | ErrorBoundary + textarea fallback（useMonacoEditor + SQL Console） | ✅   |
| ECharts 统一生命周期 | useChart 完善样式缓存/DOM有效性检测/ResizeObserver                 | ✅   |

### Phase 8: 数据整合 ✅

> **目标**: 统一数据层，消除 SQLite 碎片化

| 任务 | 说明 | 状态 |
| --- | --- | --- |
| SQLAlchemy 2.0 异步引擎 | `backend/db/async_engine.py` 双轨模式已就绪 | ✅ |
| SQLite → PostgreSQL 迁移 | `backend/db/migrate_to_pg.py` ETL + 数据验证 | ✅ |
| Alembic 迁移框架 | 初始迁移 9ab62dacebdb，31 张表 | ✅ |
| TimescaleDB 时序数据 | `backend/db/timescaledb_setup.py` hypertable+压缩+保留策略 | ✅ |
| 连接池统一管理 | `backend/db/db_init.py` + DatabaseRegistry 注册 21 个业务数据库 | ✅ |
| Cattle Global 数据整合 | `data/cattle_global/` 下 18 个独立 DB（Brazil/USA/Argentina/Australia/Canada/Climate/Comtrade/EU/FAO/India/Japan/Korea/Mexico/MLA/New_Zealand/UK/Uruguay + 主库 cattle_global.db）统一纳管 | ✅ |
| Shipping Freight 数据整合 | `shipping_freight.db`（CICFI/XSI-C/FBX 三种海运运价指数） | ✅ |

---

## 4.1 架构卫生专项（ADR-025~027，非路线图阶段）

> 本专项是 Phase 0–8 完成后、由架构一致性审计触发的一次性治理， **不属于 roadmap 的阶段编号**（roadmap 的 Phase 0 是设计系统，已 ✅）。

| 工作 | 状态 | 关联 |
| --- | --- | --- |
| 后端异步事件总线落地（core/events 试点 crawler→归一化→分析） | ✅ | ADR-025 |
| 双事件总线统一（删除遗留 shared/events，core/events 单一真相源） | ✅ | ADR-026 |
| 跨模块门禁治理（0 FAIL / 5 WARN 受治理，只减不增） | ✅ | ADR-027 |
| 双轨路由收敛排期（Legacy 814 端点 / 8 子包，strangler-fig 治理） | ✅ ADR-028 | ADR-028 |
| 文档与代码对账（SYSTEM_ARCHITECTURE / ADR-002/005 / router_registry 漂移修正 + # legacy:permanent 标记） | ✅ 完成 | ADR-028 |

## 5. 远期愿景（Phase 9+）

> **目标**: 云原生架构，弹性扩展

### 基础设施

| 方向     | 当前           | 目标                                |
| -------- | -------------- | ----------------------------------- |
| 容器编排 | Docker Compose | Kubernetes + Helm                   |
| 服务发现 | 硬编码端口     | Istio 服务网格                      |
| 部署策略 | 手动部署       | ArgoCD GitOps                       |
| 可观测性 | Prometheus     | Prometheus + Grafana + Jaeger + ELK |

### 业务扩展

| 方向     | 说明                                               |
| -------- | -------------------------------------------------- |
| 多租户   | SaaS 化改造，资源隔离 + 计费                       |
| 多数据源 | 统一接入层，支持 akshare/Tushare/Wind 等多种数据源 |
| 消息队列 | RabbitMQ/Kafka 事件驱动，解耦服务间通信            |
| 高可用   | 多区域部署 + 自动故障恢复 + 蓝绿部署               |

### 暂不推进

| 方向                 | 原因                                   |
| -------------------- | -------------------------------------- |
| 移动端原生 App       | 团队规模不支持，响应式 Web 已满足      |
| 多语言国际化（i18n） | 当前用户均为中文用户                   |
| 真正进程隔离微服务   | 当前团队规模不需要，独立部署模式已足够 |

---

## 6. 关键度量与里程碑

### 质量门禁

| 指标 | 当前值 | 目标 |
| --- | --- | --- |
| pytest | 6327 passed / 0 failed / 516 skipped | 0 failed ✅ |
| vitest | 1095 passed / 0 failed | 0 failed ✅ |
| 后端覆盖率 | Services ≥85% | 全量 ≥60% |
| 前端覆盖率 | ~30% | ≥60% |
| 架构检查 | 模块内 19 模块 / 0 错误；跨模块 0 FAIL / 5 WARN（ADR-027 受治理） | 0 错误 ✅（模块内）；跨模块 WARN 受治理 |
| ruff lint | 0 新增错误 | 0 新增 ✅ |
| vue-tsc | 349 errors | 0 errors |

### 性能目标

| 指标                   | 当前     | 目标   |
| ---------------------- | -------- | ------ |
| API P95 响应（查询类） | 未基线化 | ≤500ms |
| API P95 响应（计算类） | 未基线化 | ≤2s    |
| 前端 LCP               | 未测量   | ≤2.5s  |
| 前端 FID               | 未测量   | ≤100ms |
| 系统可用率             | 未测量   | ≥99.5% |
| 缓存命中率             | ~70%     | ≥80%   |

---

## 7. 风险与缓解

| 风险                           | 概率 | 影响 | 缓解措施                                        |
| ------------------------------ | ---- | ---- | ----------------------------------------------- |
| SQLite→PostgreSQL 迁移数据丢失 | 低   | 中   | ✅ 已缓解：ETL 脚本 + 数据校验 + 回滚方案已验证 |
| 双轨制路由长期不收敛           | 中   | 中   | 季度评估 + 明确 Legacy 永久保留域               |
| 测试覆盖率提升阻塞新功能       | 低   | 中   | P0 模块优先，P2 模块可延后                      |
| 前端性能预算未达标             | 低   | 中   | Lighthouse CI 自动拦截                          |
| API Gateway 单点故障           | 低   | 高   | 2+ 实例 + Nginx 负载均衡                        |

---

## 附录：ADR 索引

| ADR | 标题 | 位置 |
| --- | --- | --- |
| ADR-001 | Supabase Auth 选型决策 | `docs/ADR/ADR-001-supabase-auth.md` |
| ADR-002 | DDD 模块化单体架构 | `docs/ADR/ADR-002-ddd-modular-monolith.md` |
| ADR-003 | EventBus 解耦模式（mitt） | `docs/ADR/ADR-003-eventbus-decoupling.md` |
| ADR-004 | Repository 层引入 | `docs/ADR/ADR-004-repository-layer.md` |
| ADR-005 | Legacy + DDD 双轨制路由 | `docs/ADR/ADR-005-dual-track-routing.md` |
| ADR-006 | L1/L2 多级缓存架构 | `docs/ADR/ADR-006-multi-level-cache.md` |
| ADR-007 | SQLite 统一数据库 | `docs/ADR/ADR-007-unified-sqlite.md` |
| ADR-008 | 独立部署服务划分 | `docs/ADR/ADR-008-independent-deployment.md` |
| ADR-009 | SSE 流式端点规范 | `docs/ADR/ADR-009-sse-streaming.md` |
| ADR-010 | 架构模式变体声明机制 | `docs/ADR/ADR-010-architecture-pattern.md` |
| ADR-011 | 前端 TypeScript Strict 模式 | `docs/ADR/ADR-011-ts-strict.md` |
| ADR-012 | API 标准化（/api/v1/ 前缀） | `docs/ADR/ADR-012-api-standardization.md` |
| ADR-013 | 前端现代化（Vite Proxy 瘦身） | `docs/ADR/ADR-013-frontend-modernization.md` |
| ADR-014 | 后端强化（Flask 爬虫 + 连接池） | `docs/ADR/ADR-014-backend-hardening.md` |
| ADR-015 | 质量加固（测试 + 安全） | `docs/ADR/ADR-015-quality-hardening.md` |
| ADR-016 | 前端深化（Monitor UI + Lighthouse） | `docs/ADR/ADR-016-frontend-deepening.md` |
| ADR-017 | 数据整合（Cattle Global + Shipping） | `docs/ADR/ADR-017-data-integration.md` |
| ADR-018 | Argentina MAG 数据补齐 | `docs/ADR/ADR-018-argentina-mag.md` |
| ADR-019 | 多库架构与 DatabaseRegistry | `docs/ADR/ADR-019-multi-db-registry.md` |
| ADR-020 | sys_role.id 与 auth.roles.id 统一 | `docs/ADR/ADR-020-role-id-unification.md` |
| ADR-021 | 数据源隔离铁律（Single-Source-Per-Table） | `docs/ADR/ADR-021-source-isolation.md` |
| ADR-022 | 数据源治理目录（SOURCE_CATALOG） | `docs/ADR/ADR-022-source-catalog.md` |
| ADR-023 | 源→表所有权（Source-to-Table Ownership） | `docs/ADR/ADR-023-source-table-ownership.md` |
| ADR-024 | 数据血缘（Data Lineage） | `docs/ADR/ADR-024-data-lineage.md` |
| ADR-025 | 后端异步事件总线落地（采集→归一化→分析解耦） | `docs/ADR/ADR-025-backend-async-eventbus.md` |
| ADR-026 | 后端事件总线统一（core/events 单一真相源） | `docs/ADR/ADR-026-backend-eventbus-unification.md` |
| ADR-027 | 跨模块依赖技术债治理（5 条已知 WARN） | `docs/ADR/ADR-027-governed-cross-module-debt.md` |
| ADR-028 | 双轨路由收敛排期与治理（8 域权威分类 + strangler-fig） | `docs/ADR/ADR-028-dual-track-convergence-schedule.md` |
| ADR-029 | Market 双轨收敛前提纠正（端点非冗余/路径不对齐/DDD 未分层） | `docs/ADR/ADR-029-market-dualtrack-premise-correction.md` |

---

> 本文档随项目迭代持续更新。重大变更需在 `PROJECT_BOARD.md` 的 CR 区域登记。
