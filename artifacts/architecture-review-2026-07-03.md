# ART 数据分析平台 — 架构评审报告

> **评审日期**: 2026-07-03 | **版本**: v3.0.1 | **评审人**: Software Architect **代码规模**: 后端 5077 文件 (1649 .py) | 前端 613 .ts + 394 .vue (56,597 LOC) **测试**: pytest 6327✅ / vitest 1095✅ | **vue-tsc**: 349 errors

---

## 目录

1. [总体评价](#1-总体评价)
2. [架构模式评估](#2-架构模式评估)
3. [优势亮点](#3-优势亮点)
4. [架构风险与问题](#4-架构风险与问题)
5. [技术债务清单](#5-技术债务清单)
6. [架构决策记录 (ADR) 审计](#6-架构决策记录-adr-审计)
7. [改进建议（优先级排序）](#7-改进建议优先级排序)
8. [架构演进路线图](#8-架构演进路线图)

---

## 1. 总体评价

| 维度           | 评级 | 说明                                                               |
| -------------- | ---- | ------------------------------------------------------------------ |
| **架构模式**   | B+   | DDD 模块化单体选型正确，双轨制路由是务实的过渡方案                 |
| **代码组织**   | B    | 后端分层清晰，前端分层齐全；局部存在腐化（旧路由未清理、组件过大） |
| **数据架构**   | B    | 21→14 DB 收敛进步明显，但多 SQLite 仍是运维负担                    |
| **安全**       | C    | 质量审计暴露 2 个 Critical 漏洞已修复，但 RBAC 粒度偏粗            |
| **质量门禁**   | C+   | 测试数量充足但前端覆盖率仅 10.25%；vue-tsc 349 errors 未清零       |
| **运维成熟度** | B-   | Docker Compose + healthcheck 覆盖；缺少 CI/CD 完整流水线           |
| **文档完整度** | A-   | DESIGN.md + CODE_WIKI + 8 ADRs + 部署/运维文档齐全                 |

**总评: B** — 务实、可维护的模块化单体架构。设计决策审慎（双轨制、Repository 层、多级缓存），但存在质量门禁不严、多 SQLite 运维负担、部分模块职责模糊三类结构性问题。

---

## 2. 架构模式评估

### 2.1 后端：DDD 模块化单体

```
main.py → app_factory.py
  ├── 7 层中间件栈 (Prometheus → CORS → Auth → Security → RateLimit → Timing → Logging)
  ├── router_registry.py (87 路由自动发现)
  │     ├── Legacy: backend/routers/ (8 域, 40 模块) [已冻结]
  │     └── DDD:    backend/src/apps/ (18 应用) [活跃]
  └── lifespan.py (数据库初始化 + APScheduler + 缓存)
```

**评估**:

| 方面 | 评价 | 风险 |
| --- | --- | --- |
| 分层内聚 | ✅ 18/18 DDD 应用均有 api/application/domain/infrastructure 四层 | llm_settings 的 application/ 为空壳 |
| 路由注册 | ✅ 自动发现 + 双轨制，开闭原则良好 | \_ROUTER_OVERRIDES 硬编码 40+ 条映射，新增需手动维护 |
| 中间件 | ✅ 7 层完备，职责清晰 | 中间件过多可能造成请求延迟叠加 |
| CQRS | ⚠️ 部分应用有 command/queries 分拆，部分没有 | CQRS 落地不一致，ollama/scheduler 没有分拆 |
| 依赖方向 | ✅ Domain 不依赖 Infrastructure，接口定义在 domain/interfaces.py | — |

**Trade-off 确认**:

- 选择了模块化单体而非微服务 → **代价**: 无法独立扩缩容、资源竞争
- 选择了双轨制而非全量迁移 → **代价**: 两套路由并存增加认知负担（含 40 条手动 override 映射）

### 2.2 前端：Vue 3 + Pinia + 分层架构

```
View → Store (Pinia) → Repository (服务端数据) → API Client → authFetch → fetch
                ↓
              Logic (纯业务逻辑)
```

**评估**:

| 方面 | 评价 | 风险 |
| --- | --- | --- |
| 状态管理 | ✅ Pinia 36 store，user/setting/worktab 三核心有 Logic 层解耦 | 29 个 domain store 无 Logic 层，store 内逻辑偏重 |
| API 层 | ⚠️ 两种调用模式并存: createApi (quant) + authFetch 直调 (market/beef) | API 调用模式不统一，新开发者困惑 |
| Repository 层 | ✅ 12 个 Repository 隔离 Store 与 API | 仅覆盖 33% 的 Store (12/36)，beef-crawler/macro-analysis 等无 Repository |
| Composables | ✅ 三级分层: hooks(全局) → composables(业务) → per-view composables | 15+ per-view composables 目录，部分职责重叠（如 useMarketFilters 与 useMarketPriceTab） |
| 组件拆分 | ⚠️ 129/313 文件超 300 行，7 个 P0 文件 ≥1000 行 | 巨石组件仍待拆分，22 人天路线图未完全执行 |

### 2.3 数据架构：多 SQLite + 可选 PG

```
DatabaseRegistry (14 个注册 DB)
  ├── unified (主库) ← 24 个 ORM 模型
  ├── 13 个业务独立 DB (article/logs/mooket/beef_cattle/customer/...)
  └── 可选: PostgreSQL + TimescaleDB (时序数据)
```

**评估**: ADR-007 从 21→14 个数据库收敛是正确的，但 14 个仍是运维负担。跨域查询需要应用层手工 JOIN。

---

## 3. 优势亮点

### 3.1 架构决策质量高

8 个 ADR 记录了每项关键决策的 Context-Options-Decision-Consequences，例如:

- **ADR-002**: 模块化单体 vs 微服务的取舍逻辑清晰（团队 <10 人 → 微服务运维成本不可承受）
- **ADR-005**: 双轨制路由的冻结策略明确（Beef 59 端点 + Sktime 21 端点永久保留 Legacy）
- **ADR-007**: SQLite 统一的迁移策略包含分阶段执行计划

### 3.2 设计系统成熟

DESIGN.md 符合 awesome-design-md 9 章节标准，CSS 变量体系完备:

- 唯一真相来源: `tailwind.css :root`
- 暗色模式零代码适配（CSS 变量自动切换）
- 圆角/阴影/间距/排版均为固定阶梯值
- 禁止硬编码色值（有 Tailwind Token Mapping 强制约束）

### 3.3 自动发现机制设计合理

`router_registry.py` 的自动发现 + 排除列表 + 覆盖映射模式，避免了手动维护 87 个路由的注册代码，是典型的 Convention over Configuration。

### 3.4 中间件栈完备

7 层中间件覆盖了认证、安全头、限流、请求追踪、日志等关键横切关注点，且顺序正确（外层 Prometheus → 内层 Logging）。

### 3.5 因子引擎架构优雅

`UnifiedFactorRegistry` + 纯文本元数据解析 + 惰性导入 + 三级回退计算，实现了:

- 因子自动发现（builtin/alpha101/alpha191/custom 四目录）
- 不导入模块的元数据扫描（性能优化）
- 与 Monaco 编辑器的双向互通（编辑→注册→回测）

---

## 4. 架构风险与问题

### 🔴 Critical

| # | 问题 | 影响 | 根因 |
| --- | --- | --- | --- |
| C1 | **vue-tsc 349 errors 未清零** | 类型系统可靠性受损，重构时无安全保障 | strict:true 后新增 43 个，原始 306 个未清理 |
| C2 | **前端覆盖率 10.25%** | 重构/回归无安全网，巨石组件拆分风险高 | 缺少单元测试文化，大组件难以测试 |

### 🟡 High

| # | 问题 | 影响 | 根因 |
| --- | --- | --- | --- |
| H1 | **14 个 SQLite DB 运维负担** | 备份需 14 个文件，跨域查询困难 | ADR-007 收敛未完成 |
| H2 | **API 调用模式双轨制** | createApi vs authFetch 直调不统一，新开发者困惑 | quant 域迁移后其他域未跟进 |
| H3 | **DDD 应用间 CQRS 不一致** | llm_settings 无 application 层，ollama/scheduler 未分拆 command/queries | 早期创建时标准未定型 |
| H4 | **\_ROUTER_OVERRIDES 40 条硬编码映射** | 新增 DDD 应用需手动维护映射表 | 自动发现无法推测 prefix，fallback 到手动配置 |

### 🟢 Medium

| # | 问题 | 影响 | 根因 |
| --- | --- | --- | --- |
| M1 | **7 个 P0 巨石组件 (≥1000 行)** | 单文件难以理解、测试、复用 | 22 人天拆分路线图仅部分执行 |
| M2 | **Repository 层覆盖不足 (33%)** | 29 个 Store 仍直调 API | 引入 Repository 是渐进式的 |
| M3 | **Domains store 无 Logic 层解耦** | Store 内逻辑与状态混合，测试困难 | 仅有 user/setting/worktab 三核心享受 Logic 层 |
| M4 | **爬虫模块架构分散** | backend/crawlers/ + backend/beef_crawler/ + 各 DDD crawler app | 历史演进，未统一 |
| M5 | **中间件 7 层栈延迟叠加** | 每个请求经 7 层中间件处理 | 设计审慎但可定期 profiling 确认开销 |

---

## 5. 技术债务清单

### 5.1 代码质量

| 债务项 | 当前状态 | 清理成本 | 优先级 |
| --- | --- | --- | --- |
| vue-tsc 349 errors | strict:true 后未清零 | 5-7 人天 | P0 |
| 前端覆盖率 10.25%→60% | 核心域 (quant/market) 无测试 | 15-20 人天 | P1 |
| 129 个超 300 行文件 | 7 个 P0 ≥1000 行待拆分 | 22 人天 (已有路线图) | P1 |
| ESLint 26k errors (99.6% 可自动修) | `eslint --fix` 即可解决 | 0.5 人天 | P1 |
| any 类型 129 处 | 从 744 降至 129 (↓83%) | 1-2 人天 | P2 |

### 5.2 架构债务

| 债务项 | 方案 | 成本 | 优先级 |
| --- | --- | --- | --- |
| API 调用模式统一 | 全部迁移到 createApi/createRawApi | 3-5 人天 | P1 |
| llm_settings DDD 补全 | 添加 application 层 CQRS | 0.5 人天 | P2 |
| Repository 覆盖扩展到全部 Store | 分域渐进创建 | 5-8 人天 | P2 |
| multi-SQLite → unified SQLite | ADR-007 继续收敛 (14→3: unified + logs + cache) | 8-10 人天 | P2 |
| 爬虫模块统一 | 全部纳入 backend/src/apps/crawler/ DDD 模块 | 3-5 人天 | P3 |

---

## 6. 架构决策记录 (ADR) 审计

| ADR | 决策 | 状态 | 审计意见 |
| --- | --- | --- | --- |
| ADR-001 | Supabase Auth | ✅ Accepted | 正确。自建 JWT 维护成本不可接受 |
| ADR-002 | DDD 模块化单体 | ✅ Accepted | 正确。团队规模不支持微服务。需关注模块边界是否在实践中腐化 |
| ADR-003 | EventBus (mitt) | ✅ Accepted | 正确。但部分 Store 仍存在直接 import（如 macro-analysis store 直接引用 cpi store） |
| ADR-004 | Repository 层 | ✅ Accepted | 正确。但执行不彻底，仅 33% Store 覆盖 |
| ADR-005 | 双轨制路由 | ✅ Accepted | 正确。需定期审查 Legacy 路由冻结是否被违反 |
| ADR-006 | L1/L2 多级缓存 | ✅ Accepted | 正确。但 CacheManager 实际使用情况需验证 |
| ADR-007 | SQLite 统一 | ⚠️ Partially Done | 从 21→14 收敛，未达最终目标（3个DB） |
| ADR-008 | 独立部署服务 | ✅ Accepted | 正确。代码已支持，但实际部署是否验证？ |

**ADR 合规性检查**: 抽查 `_LEGACY_FROZEN = True` 是否被违反 — 需验证最近 3 个月是否有新端点添加到 `backend/routers/`。

---

## 7. 改进建议（优先级排序）

### P0 — 立即执行 (本周)

#### 7.1 清零 vue-tsc errors

```
目标: vue-tsc --noEmit → 0 errors
方案: 按文件分组修复，先从高频引用文件开始
预计: 5-7 人天
```

349 个 errors 中大部分应为类型标注缺失和可选链问题。建议：

1. 批量 `eslint --fix` 先消除 26k 自动可修复问题
2. 手动修复剩余 ~100 个类型错误
3. CI 中启用 `vue-tsc --noEmit` 阻止新增

#### 7.2 ADR-003 合规性审查

```bash
# 检查 Store 之间是否存在直接 import（违反 EventBus 解耦）
grep -rn "from.*store/modules" src/store/modules/ | grep -v "index.ts"
```

发现直接 import 后:

1. 迁移到 mitt EventBus
2. 按 ADR-003 建立事件命名规范

### P1 — 本月执行

#### 7.3 API 调用模式统一

```typescript
// 现状: 两种模式并存
// Pattern A: createApi (quant 域)
const { req } = createApi(API_PREFIX.STRATEGY)
// Pattern B: authFetch 直调 (market/beef 域)
const url = `${SQLITE_API_URL}/market-data/products?${queryParams}`

// 目标: 全部统一到 createApi/createRawApi
```

优先迁移 market/beef 域的 20+ 个 API 文件。

#### 7.4 前端核心域测试覆盖

目标: quant-analysis + market-analysis 两大核心域覆盖率达 60%

优先覆盖:

1. `useMarketFilters` — 上次修复 Bug（options 缺失 "categories" 字段）若有测试可提前发现
2. `useFuturesDiscount` — 期货折价核心计算逻辑
3. `useBeefSetArbitrage` — 件套套利图数据处理

#### 7.5 P0 巨石组件拆分

按已有路线图执行:

1. backtest-hub/index.vue (≥1000 行) — 当前在拆
2. 因子分析面板
3. 其余 5 个 P0 文件

#### 7.6 Router Override 映射表自动化

当前 `_ROUTER_OVERRIDES` 40 条硬编码。建议 DDD 应用在 `api/controllers.py` 中导出 `__router_meta__`:

```python
# backend/src/apps/futures_discount/api/controllers.py
__router_meta__ = {
    "prefix": "/api/v1/futures-discount",
    "domain": "futures_discount",
    "tags": ["期货折价"],
}
router = APIRouter(prefix=__router_meta__["prefix"], ...)
```

router_registry 优先读取 `__router_meta__`，only fallback to `_ROUTER_OVERRIDES`。

### P2 — 本季度执行

#### 7.7 Repository 覆盖扩展

为其余 24 个 Store 创建 Repository 层。优先 macro-analysis (当前直调 API)、beef-crawler (当前直调 API)。

#### 7.8 SQLite 继续收敛 (14→5)

分阶段执行:

1. 合并低频 DB: customer + inventory + base_data → unified
2. 合并牛肉相关: beeftochina + beef_cattle + roujiaosuo → unified (带 schema 前缀)
3. 保留独立: logs.db (高频写入)、market_insight.db (独立分析场景)

#### 7.9 中间件性能 Profiling

在 `RequestTimingMiddleware` 中增加逐中间件的耗时分解:

```python
# 每个中间件处理前后打点
# Prometheus histogram: middleware_duration_seconds{middleware="auth|rate_limit|..."}
```

确认 7 层栈的请求延迟开销是否在可接受范围 (P99 < 5ms)。

### P3 — 下季度执行

#### 7.10 爬虫模块统一

```
现状:
  backend/crawlers/          ← 公共爬虫 + 配置
  backend/beef_crawler/      ← 独立的牛肉爬虫
  backend/src/apps/crawler/  ← DDD 爬虫管理

目标:
  backend/src/apps/crawler/
    ├── api/         ← 爬虫管理接口
    ├── domain/      ← 爬虫任务/进度实体
    ├── infrastructure/
    │   ├── beeftochina/  ← 牛肉中国爬虫
    │   ├── niuxiaohao/   ← 牛小号爬虫
    │   ├── roujiaosuo/   ← 肉交所爬虫
    │   └── mooket/       ← Mooket 市场数据
    └── application/ ← 统一调度命令
```

#### 7.11 Legacy 路由清理审查

验证 ADR-005 的冻结策略未被违反:

1. 扫描最近 6 个月 `backend/routers/` 下的 git log
2. 检查是否有新端点新增（非 Bug 修复）
3. 评估是否可将 Sktime (21 端点) 迁移到 DDD（当前理由"领域特殊"，但 21 端点不算大）

---

## 8. 架构演进路线图

```
当前 (2026-07)           H2 2026              2027 Q1
─────────────────────────────────────────────────────
vue-tsc 349→0    ────  覆盖率 10%→60%  ────  14 DB→3 DB
API 双轨→统一    ────  P0 巨石组件拆完  ────  Repository 100%
ADR 合规审查     ────  Router auto meta  ────  爬虫模块统一
                        ESLint 26k→0          CI/CD 完整流水线
```

**关键原则**:

1. **质量先行** — 类型安全 + 测试覆盖是重构的安全网，应优先于功能开发
2. **渐进收敛** — 不一刀切，每次迁移控制在一个域内
3. **ADR 驱动** — 每个架构变更必须有 ADR 记录 Context/Decision/Consequences

---

## 附录 A: 项目结构速查

```
backend/
├── main.py                    ← FastAPI 入口
├── core/                      ← 横切关注点 (auth/middleware/lifespan/router_registry)
├── db/                        ← SQLAlchemy ORM + DatabaseRegistry
├── src/apps/                  ← 18 个 DDD 应用 (api/app/domain/infra)
├── routers/                   ← Legacy 路由 (已冻结)
├── crawlers/                  ← 爬虫模块 (待统一)
├── modules/factor_engine/     ← 因子计算引擎
├── factors/                   ← 统一因子注册表 (builtin/alpha101/alpha191/custom)
├── beef_crawler/              ← 独立牛肉爬虫
└── migrations/                ← Alembic 迁移

src/ (前端)
├── api/        (71 files)  ← API 调用层 (两种模式)
├── store/      (36 files)  ← Pinia 状态管理
├── views/                   ← 页面组件 (按路由域组织)
├── components/              ← 共享组件 (core/business/common/quant-analysis)
├── hooks/                   ← 全局 composables
├── composables/             ← 业务 composables
├── logic/                   ← Store 逻辑解耦层 (仅 3 个核心)
├── repositories/ (12 files) ← 数据访问抽象层
├── services/    (10 files)  ← 认证服务层
├── router/      (14 files)  ← 路由 + 守卫 + 核心
├── types/       (18 files)  ← TypeScript 类型
├── plugins/     (4 files)   ← Supabase + ECharts
└── strategies/  (16 files)  ← 预置策略
```

## 附录 B: 关键指标

| 指标           | 当前值  | 目标 | 评估 |
| -------------- | ------- | ---- | ---- |
| 后端测试数     | 6327    | 维持 | ✅   |
| 后端覆盖率     | ~70%    | 80%  | ⚠️   |
| 前端测试数     | 1095    | 3000 | ❌   |
| 前端覆盖率     | 10.25%  | 60%  | ❌   |
| vue-tsc errors | 349     | 0    | ❌   |
| ESLint errors  | 26,000  | 0    | ❌   |
| any 类型数     | 129     | 0    | ⚠️   |
| 超 300 行文件  | 129/313 | 0    | ❌   |
| SQLite DB 数   | 14      | 3    | ⚠️   |
| ADR 数量       | 8       | —    | ✅   |
| 设计系统覆盖   | 100%    | —    | ✅   |

---

_本报告基于代码静态分析 + ADR 审计 + 工作记忆中的质量审计数据生成。所有建议均为可执行方案，附预估成本和风险。_
