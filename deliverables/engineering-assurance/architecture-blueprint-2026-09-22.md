# ART 数据分析平台 · 顶层架构设计与长期演进路线

| 项       | 值                                                                        |
| -------- | ------------------------------------------------------------------------- |
| 版本     | v1.0（提案，待评审）                                                      |
| 日期     | 2026-09-22                                                                |
| 范围     | 全系统（后端 FastAPI / 前端 Vue3 / 数据层 / 交付流水线）                  |
| 基线来源 | 本次工作区静态扫描 + `full_suite_report.txt`（2026-09-22 21:57 全量运行） |
| 状态     | Proposed — 待确认后落为 ADR-033~036                                       |

---

## 0. TL;DR — 先说结论

**不要拆微服务。** 这个系统的模块边界治理得比大多数所谓"微服务"项目都干净——23 个应用之间只有 ~80 条跨模块导入边（见 §2）。真正拖累系统的不是耦合，是另外三件事：

| 优先级 | 结论 | 一句话行动 |
| --- | --- | --- |
| 🔴 P0 | **验证回路已失守**：全量测试 21m35s、111 条失败，测试不再能当门禁 | 先止血：红色归零 + 套件分片到 5 分钟内 |
| 🔴 P0 | **数据源注册表分裂成 4 份手工清单**，加一个国家要改 ≥4 处，漂移**已经在发生** | 建立单一 Source Registry，其余全部派生 |
| 🔴 P0 | **数据层 55 个 SQLite（前 20 个已 >3.3GB）无 catalog、无 ownership 契约** | 联邦目录 + 分层存储策略落地 |
| 🟡 P1 | crawler 一个 app 占后端 39.4%（92K 行），且是变更最频繁的模块 | 域内二次切分（不是拆服务，拆才是真解耦） |
| 🟡 P1 | 前端 views 20.7 万行按"页面"而非"域"组织，与后端子域不对齐 | 渐进域化 + 契约生成 |
| 💭 P2 | 覆盖率度量失真（`*_boost.py` 巨石测试 / 阈值写在注释未生效） | 换成有断言质量指标的真金字塔 |

**核心判断**：继续模块化单体（ADR-002 的方向是对的），但要把"文档里的边界"升级成"**CI 里跑出来的边界**"。本文给出 4 条 ADR 草案与分阶段退出条件。

---

## 1. 量化基线（后续所有改进以此为准）

### 1.1 后端

| 模块                            | 文件数         | 行数         | 占比      |
| ------------------------------- | -------------- | ------------ | --------- |
| **crawler**                     | **311**        | **91,970**   | **39.4%** |
| market_data                     | 137            | 32,949       | 14.1%     |
| market_insight                  | 67             | 18,499       | 7.9%      |
| backtest                        | 62             | 14,219       | 6.1%      |
| strategies                      | 98             | 13,253       | 5.7%      |
| trading                         | 43             | 11,056       | 4.7%      |
| macro_analysis                  | 36             | 10,065       | 4.3%      |
| workflow                        | 66             | 9,890        | 4.2%      |
| 其余 15 个 app                  | 314            | 31,393       | 13.5%     |
| **apps 合计**                   | **1,141**      | **233,294**  | 100%      |
| shared                          | 82             | 15,875       | —         |
| db / bootstrap / infrastructure | 50             | 5,919        | —         |
| **后端 Python 总计**            | **1,898 文件** | **~255K 行** | —         |

REST 端点（路由装饰器统计）：**700 个**。

### 1.2 前端

| 目录         | 文件数         | 行数         | 备注                                        |
| ------------ | -------------- | ------------ | ------------------------------------------- |
| **views**    | **764**        | **207,257**  | 占前端 58.6%，按页面树组织                  |
| components   | 146            | 38,324       |                                             |
| utils        | 135            | 32,907       | 含 `cattle-global/extractors-core.ts`(2195) |
| api          | 83             | 24,760       | 13 个子目录，含漂移目录                     |
| store        | 46             | 9,379        |                                             |
| 其余         | 243            | 40,787       | hooks/types/router/config…                  |
| **前端总计** | **1,417 文件** | **~353K 行** |                                             |

### 1.3 数据层

- SQLite 文件：**55 个**；前 20 个合计已 **>3.3GB**
- 最大：`data/app/market_prices.db` 821MB、`data/cattle_global/cattle_fao.db` 592MB、`data/crawler/mooket_products.db` 501MB
- `docker-compose.yml` 另有 **TimescaleDB + Redis**，与 SQLite 并存 → 存在双真相源风险

### 1.4 验证与交付

| 指标 | 实测值 | 期望 |
| --- | --- | --- |
| 全量 pytest | **111 failed / 7633 passed / 445 skipped / 29 xfailed / 2 errors** | 0 failed |
| 全量耗时 | **1295s（21m35s）** | ≤ 300s（PR 反馈回路） |
| 前端测试 | 58 文件 / 11,374 行 vs views 207K 行 | 与高风险模块同量级 |
| `*_boost.py` 巨石测试 | **14 个文件 / 887KB**（最大 2920 行） | 拆为语义化用例，禁止新增 |
| `coverage.json` 快照 | 4.9%（99,266 statements）⚠️ 疑为子集运行口径 | 需统一口径后重测 |
| CI 工作流 | 11 个（含 deploy / e2e / coverage-gate / lighthouse / perm_lint） | — |
| coverage 阈值 | 写作注释「后端 60 / 前端 50」，**未在配置中生效** | 生效并随偿还收紧 |
| 已有 ADR | **32 条**（ADR-001~032） | ✅ 行业少见的优势，需保持 |

> ⚠️ 4.9% 这个数字**不可直接引用为全量覆盖率**：该文件为最近一次运行快照，CI 配置 `--cov=backend` 与全量套件口径可能不一致。建议 Phase 0 先做一次统一口径基线重测，再谈阈值。

---

## 2. 架构诊断（按严重度）

### 🔴 P0-1 数据源注册表分裂为 4 份手工清单 —— 开放封闭原则已被破坏

新增一个数据源（如今天的 uk / japan）必须同步**四处独立定义**，且前端另有多份国别映射：

| # | 注册点 | 位置 | 维护方式 |
| --- | --- | --- | --- |
| 1 | `_SOURCE_META` | `backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py:83` | 手工字典（含 `country`/`source_type`/`data_class`/`tables[]`） |
| 2 | `COLLECTOR_REGISTRY` | `backend/src/apps/crawler/cattle_global/infrastructure/collectors/__init__.py:81` | **独立**手工字典 |
| 3 | `COLLECTOR_REGISTRY`（第二份） | `backend/src/apps/crawler/cattle_global/shipping/infrastructure/collectors/__init__.py:23` | **又一份**独立字典 |
| 4 | `DB_PATHS` | `backend/src/shared/core/config.py:399` | 手工 `dict[str, Path]` |
| 5 | 前端国别/维度映射 | `src/utils/cattle-global/fetcher.ts:129/254/377`、`trade-dimension-meta.ts:69` | 手工 TS 对象 |

**派生项（健康）**：`_ALLOWED_SOURCES`（`_base_repositories.py:901`）、`ALL_SOURCES`（`collectors/__init__.py:126`）——这两个是从上面派生的，方向正确。

**漂移已经在发生的铁证**（取自今天的全量报告）：

```
FAILED test_uk_source_regression.py::TestOtherCountriesUnaffected::test_existing_country_in_source_meta[japan]
  AssertionError: 'japan' 从 _SOURCE_META 中丢失
FAILED test_uk_source_regression.py::TestOtherCountriesUnaffected::test_existing_country_in_db_paths[japan]
  AssertionError: 'japan' 从 DB_PATHS 中丢失
FAILED test_uk_source_regression.py::TestFrontendConsistency::test_all_frontend_mappings_in_backend[japan-japan]
  AssertionError: 前端 japan→japan 不在后端 _SOURCE_META 中
FAILED test_uk_source_regression.py::TestDataPath::test_cattle_uk_db_is_file
  AssertionError: cattle_uk.db 不是文件
```

注意这里最讽刺的一点：**测试捕获了漂移，但没人修**——因为全量套件已有 111 条失败，红签失去了信号意义。P0-1 和 P0-2 是同一个根因的两面。

### 🔴 P0-2 验证回路失守（21m35s + 111 红）

- 21 分钟意味着"改一行跑一次"不成立 → 开发者转向局部运行 → 全红长期不被治理
- 14 个 `*_boost.py`（887KB）表明历史上用过"批量生成测试"冲量。**LOC ≠ 有效断言**：`test_services_trade_boost.py` 2920 行，其失败检测能力需要单独评估
- 前端 views 20.7 万行只有 58 个测试文件 → 最大的资产同时是最大的风险敞口

### 🔴 P0-3 数据层无 catalog、无 ownership 契约

55 个 SQLite 各自为政，且同时存在 TimescaleDB。会产生三类问题：

1. **跨源查询不可能**：想知道"某国产量 + 价格 + 出口"要跨 3~4 个 db 手工 join
2. **血缘不可追溯**：`data_class`（raw/normalized/proxy/derived）在 ADR-024 有定义，但无机器可校验的执行点
3. **备份/容量不可控**：单个 db 821MB，SQLite 在并发写下的锁竞争随数据量上升

### 🟡 P1-4 crawler 巨石（92K 行 / 311 文件）

它其实是一个**伪装成单个 app 的子域集群**：`cattle_global/` 下含各国 adapter、collector、repository、shipping 子系统，还带着 `market_data/easyxt`（1851 行）这类第三方封装。最大的 `uruguay_adapter.py` 3471 行。

### 🟡 P1-5 前端按页面而非按域组织

`views` 207K 行占前端 58.6%，目录按「菜单结构」而非「限界上下文」切，导致：

- `utils/cattle-global/*`（2195 + 1941 + 1527 行）这类**领域逻辑**掉进了 `utils/`——这是最典型的贫血迹象：业务逻辑没有家
- 后端已按 DDD 分包，前端没跟上 → 前后端概念不对齐，靠人肉记忆映射（`fetcher.ts` 的手工国别字典就是产物）

**好消息**：`src/views` 里直接调 axios 的文件数 = **0**，ADR-019（前端数据访问标准）执行得很干净。这是继续重构的基础。

### 🟡 P1-6 API 层漂移 + 700 端点无契约守卫

`src/api/` 下有 13 个子目录，其中 `other/`、`backend/develop/`、`mock/` 是明显漂移位。端点路径重复出现（`/api/v1/code` ×17、`/api/v1/gateway/` ×12、`/api/v1/cattle` ×10）。尚无"后端 OpenAPI → 前端客户端"的契约一致性校验。

### 💭 P2-7 治理机制未闭环

32 条 ADR 是强项，但缺少把 ADR 变成可执行门禁的那一环（除 perm_lint 外）。例：coverage 阈值 60/50 只写在 `.github/workflows/ci-coverage-gate.yml:8-9` 的注释里，没有真正 fail 的配置。

---

## 3. 目标架构

### 3.1 形态决策：模块化单体（保持不变）——以及为什么

| 选项 | 理由 | 判据 |
| --- | --- | --- |
| **A. 模块化单体（推荐）** | 单人/小团队；当前跨模块依赖仅 ~80 边、且已纳入治理；拆服务会带来分布式事务、网络故障、多仓 CI 的成本，收益为 0 | 团队规模 < 独立部署需求；端点 700 个但共享同一份数据与身份 |
| B. 微服务 | 仅在"团队需要独立发版节奏 / 某些模块需独立伸缩"时成立 | 当前无此诉求。**且此决策高度不可逆**（拆出去容易，合回来极难） |
| C. 事件驱动优先 | crawler 与下游确实异步解耦，但强一致查询占多数 | ADR-025/026 已有事件总线用于解耦，够用了，不必全面推进 |

**结论**：保持模块化单体。所有"拆分"工作都在**进程内进行**（Python package 边界 + 门禁），随时可以回滚；如果未来真要拆服务，今天的干净边界正好是切分线。**这是可逆性最高的选择。**

### 3.2 目标分层契约

```
┌─ 交付层 ────────────────────────────────────────────────┐
│  Vue3 views / components        ← 按限界上下文重组        │
├─ 契约层 ────────────────────────────────────────────────┤
│  OpenAPI schema 生成 → TS 客户端（唯一数据入口）           │
├─ 应用层(API) ───────────────────────────────────────────┤
│  apps/*/api  →  application/(handlers|services)         │
├─ 领域层 ────────────────────────────────────────────────┤
│  domain: entities / value objects / domain services     │
│  ★ Source Registry（单一真相源）★ Data Catalog           │
├─ 基础设施层 ────────────────────────────────────────────┤
│  repositories / adapters / collectors / external API    │
├─ 数据层 ────────────────────────────────────────────────┤
│  联邦 SQLite（按 data_class 分层）＋ TimescaleDB（时序）   │
└─────────────────────────────────────────────────────────┘
```

依赖方向铁律：**api → application → domain ← infrastructure**。反向依赖一律走 domain 里的抽象接口（端口）+ 事件总线（已有 ADR-025/026）。

### 3.3 限界上下文建议（现状 23 个 app → 6 个上下文集群）

| 上下文 | 承载 app | 说明 |
| --- | --- | --- |
| **数据采集** | crawler（含 cattle_global / 各海外源） | 唯一写方，产出 raw 数据 + SourceRegistered 事件 |
| **行情与市场数据** | market_data、market_insight、macro_analysis、futures_discount | 消费采集产物，产出 normalized |
| **量化研究** | strategies、backtest、performance、trading | 因子/回测/执行，读写分离明显，未来最可能先独立 |
| **平台服务** | iam、system、monitor、monitoring、gateway、dashboard | 横切能力 |
| **工作流与自动化** | workflow、code_generator、llm_settings、ollama | LLM 辅助与编排 |
| **运营支撑** | crm、business、datacenter、data | 低频变更 |

当前的跨模块依赖top：`system → market_data`(24)、`workflow → strategies`(11)、`market_data → market_insight`(10)、`strategies → backtest`(9)。**除 system → market_data 需评审外，其余方向基本合理**（都在上下文内部或上下游关系内）。

---

## 4. ADR 草案

### ADR-033：数据源单一注册表（Source Registry）

**状态**：Proposed

**Context**：新增数据源需同步 4 处手工清单（`_SOURCE_META` / `COLLECTOR_REGISTRY` ×2 / `DB_PATHS`）+ 前端多处映射，已产生实际漂移（japan/uk 用例失败）。

**选项对比**：

| 选项 | 优点 | 代价 |
| --- | --- | --- |
| **A. 单一声明式 Registry + 代码生成/派生（推荐）** | 加源只改 1 处；可做 YAML schema 校验与 CI 校验；前端映射可由 registry 导出 | 需要一次迁移（生成现有 4 处的等价内容）；引入一层间接（但仅编译期） |
| B. 保持现状，加测试把 4 处钉住 | 改动最小 | **测试已经存在且已经在报警了没用**；维护成本随源线性增长，本质未解 |
| C. 数据库表存储 registry | 运行时可动态加源 | 采集器类本身仍需代码；增加启动依赖与一致性问题 |

**决策**：采纳 A。声明式 `sources.yaml`（含 source_id / country / source_type / data_class / db_target / tables / collector_class）；`_SOURCE_META`、`COLLECTOR_REGISTRY`（两份合并）、`DB_PATHS`、前端国别映射**全部改为构建期派生或运行时从 registry 加载**。保留 `ALL_SOURCES`、`_ALLOWED_SOURCES` 现有的派生模式（方向本来就对）。

**Consequences**：

- 更容易：加源从改 4 处降到改 1 处；漂移在 CI 层被结构性消灭；前端/后端概念自动对齐
- 更难：registry schema 变更需要迁移脚本；短期内需同时维护兼容 shim
- **风险**：务必用"先生成再比对"的迁移方式（从现有 4 处导出候选 registry → diff → 一致后才切换），不要手写重写

---

### ADR-034：联邦数据目录与存储分层

**状态**：Proposed

**Context**：55 个 SQLite（>3.3GB）无统一 catalog，跨源查询需手工拼装，同时存在 TimescaleDB 造成双真相源疑问。

**选项对比**：

| 选项 | 优点 | 代价 |
| --- | --- | --- |
| **A. 联邦目录 + 分层存储（推荐）** | 保持各库物理独立（写入路径不变，风险低）；新增 Data Catalog 作为逻辑真相源；跨源查询走 catalog 路由 | 跨库 join 仍需应用层聚合 |
| B. 全量迁入 TimescaleDB/PostgreSQL | 真正的单一存储，跨源 SQL 直接可用 | 迁移规模巨大（30+ 亿行级），破坏现有 55 个 db 的全部写入代码；**高度不可逆** |
| C. 维持现状 | 零成本 | 每加一个分析需求人工成本高；血统审计不可执行 |

**决策**：采纳 A。

1. 引入 **Data Catalog**：每张表登记 `owner_context / data_class / freshness_sla / schema_hash / source_id`
2. **分层策略**：raw（采集落库）→ normalized（清洗）→ derived（派生），按 `data_class` 决定保留期与备份策略
3. **TimescaleDB 定位澄清**：仅承载高频时序（tick/分时行情），其余业务表留 SQLite；两者边界写进 catalog，禁止同表双写
4. 大库治理：>500MB 的库（market_prices / cattle_fao / mooket_products）先做分区 + 历史归档冷存

**Consequences**：

- 更容易：血统/新鲜度可做机器校验；容量可预测；跨源分析成为可能
- 更难：catalog 本身要维护（用 CI 从 DDL 自动抽取，避免又变成手工账）
- 明确放弃：短期内的"跨库 SQL join"

---

### ADR-035：测试金字塔与套件分片（把验证回路抢回来）

**状态**：Proposed

**Context**：全量 21m35s / 111 failed；14 个 `*_boost.py` 巨石测试；前端 views 207K 行仅 58 个测试文件。

**决策**：

1. **红色归零优先于一切**：111 条失败按根因聚类（P0-1 的 registry 漂移预计能消掉相当一部分），修不了的在 `pytest.ini` 显式 `xfail(reason=)`，禁止裸 skip
2. **三层分片**（CI 按改动路径选择性执行）：
   - `unit`（< 60s）：纯逻辑、domain 层，每次 push 必跑
   - `integration`（< 5min）：涉及 repository/SQLite 的用例
   - `regression`（异步/夜间）：全数据源、耗时.Session
3. **禁止新增 `*_boost.py`**；现有 14 个按语义拆分，**并为每个拆分后的用例标注被测风险点**（LOC 不作为质量指标）
4. **覆盖率口径统一**：先做一次全量基线重测，重设 `fail_under` 到"当前值 + 容忍带"，每个 Phase 收紧（把 60/50 从注释搬出来）
5. **断言质量指标**：新增"变异测试/关键路径冒烟命中率"作为补充（至少：每个 crawler adapter 必须有 1 个"源结构变更时能失败"的用例）

**Consequences**：

- 更容易：PR 反馈进入 5 分钟内；红签重新具备信号价值；重构有人兜底（这是做 P1 重构的**前置条件**）
- 更难：需要对 111 条失败逐个定责；CI 编排变复杂
- **依赖**：这是后续所有重构的前提。**先做这个，再动架构。**

---

### ADR-036：前端渐进域化与契约生成

**状态**：Proposed

**Context**：views 207K 行按页面组织；`utils/cattle-global/*`（5663 行）承载领域逻辑却放在 utils；`src/api` 有漂移目录；700 端点无契约校验。

**决策**：

1. **契约先行**：后端 OpenAPI → 生成 TS 客户端 + 类型，保留手写封装作为业务语义层（不直接扔掉现有 83 个 api 文件，而是逐步在其上收口）
2. **域化下沉**：`utils/cattle-global/extractors-*.ts`、`brazil-aggregator.ts` 迁至 `src/domains/cattle-global/`（`model/`、`extract/`、`aggregate/`），与后端 `crawler.cattle_global` 概念对齐
3. **清理漂移**：`src/api/other/`、`src/api/backend/develop/`、`src/api/mock/` 三选一處理（合并到对应域目录 / 删除 / 移入 mock 专用噪声区并禁用生产构建）
4. **重复端点去重**：`/api/v1/code` ×17、`/api/v1/gateway/` ×12 → 单一 `endpoints` 常量模块引用
5. **CI 契约门禁**：前端客户端与 OpenAPI diff 不一致即 fail

**Consequences**：

- 更容易：后端改字段 → 前端类型报错，漂移不可能静默；前后端概念对齐后新人上手成本下降
- 更难：一段时间内存在"生成代码 + 手写封装"双层，需要明确谁负责什么
- 明确放弃：一次性重写前端（views 20 万行，风险和收益不成比例）

---

## 5. 长期演进路线（退出条件驱动，不承诺时间）

> 用**退出条件**而非日历排期——达到条件才进下一阶段，避免"按时间迁移"导致半成品状态叠加。工作量用 T 恤尺码（S/M/L/XL）表示相对成本。

### Phase 0 · 止血（S~M）

**目标**：恢复验证的可信度与速度。

- [ ] 统一覆盖率口径，产出基线数字（不要先谈阈值）
- [ ] 111 条失败根因聚类；registry 漂移类（japan/uk）通过 ADR-033 收口
- [ ] 其余失败逐条定责：修 / 显式 `xfail(reason)` / 删除失效用例
- [ ] 套件分片三层的第一次切分，`unit` 层 < 60s

**退出条件**：`全量 failed = 0` 且 `unit 层 < 60s` 且 `覆盖率基线数字已发布`。

> ⚠️ **此为全部后续工作的硬门槛**。跳过这步去做重构 = 在无护栏的高速公路上飙车。

### Phase 1 · 边界可执行化（M）

**目标**：把 32 条 ADR 里的边界变成 CI 里的失败。

- [ ] 已有跨模块依赖门禁固化为流水线必检
- [ ] 新增守护：单文件 ≤ 1000 行（存量 `--baseline` 冻结，只卡新增）
- [ ] OpenAPI → 前端契约一致性门禁（ADR-036 第 1、5 条）
- [ ] coverage `fail_under` 从注释搬进配置，设为基线 + 容忍带

**退出条件**：上述 4 项在 PR 上真实 fail 一次（**必须验证门禁会响**），并产生一次"被门禁拦下"的真实记录。

### Phase 2 · 数据源与数据层重构（L）

**目标**：消灭 P0-1 与 P0-3。

- [ ] ADR-033：registry 导出比对 → 切换 → 删旧（先生成比对，绝不手写重写）
- [ ] ADR-034：Data Catalog（从 DDL 自动抽取，禁止再变手工账）+ data_class 分层
- [ ] 大库（>500MB）归档冷存策略落地
- [ ] TimescaleDB 边界文档化 + 禁双写校验

**退出条件**：新增一个国家/数据源的改动点位从 4 处 → 1 处（**用一个真实新源做端到端验证**，不是靠论证）；catalog 覆盖 100% 生产表。

### Phase 3 · 前端域化（L~XL）

**目标**：前端结构对齐后端子域。

- [ ] `domains/` 目录建立，`utils/cattle-global` 域逻辑下沉
- [ ] 最高风险 views 优先（`BrazilLiveCattleSection.vue` 1102 行、`CattleGlobalPanel.vue` 1088 行）
- [ ] 三个漂移目录清理，重复端点去重
- [ ] Pinia store 单一真相源治理

**退出条件**：`utils/` 不再含任何业务域逻辑；views 单文件 ≤ 800 行；前端测试覆盖向高风险模块对齐。

### Phase 4 · 可选拆分探索（XL，非必须）

仅当出现**明确触发信号**（团队扩展需独立发版 / 某模块需独立伸缩 / 故障隔离需求）时才启动，从"量化研究"上下文试点拆分为独立服务。在此之前**一律不做**。

**不做清单（明确写死）**：

- ❌ 全量微服务化 —— 团队规模与部署诉求都不支持，且高度不可逆
- ❌ 前端一次性重写 —— 20 万行 views 的风险收益比不成立
- ❌ 无护栏的大范围"顺手重构" —— 每一轮结构变更必须有对应的 Phase 0 门禁兜底
- ❌ 用 LOC/测试行数作为质量指标 —— 14 个 `*_boost.py`（887KB）已经是反例，改用"变更能否被测试捕获"来度量

---

## 6. 架构守护清单（Fitness Functions）

| #   | 守护对象   | 门禁                                  | 现状                   | 目标    |
| --- | ---------- | ------------------------------------- | ---------------------- | ------- |
| 1   | 跨模块依赖 | 已有 CI 检查                          | ✅ 0 FAIL/0 WARN       | 保持    |
| 2   | 巨型文件   | 新增：≤1000 行（仅卡新增）            | 🔴 存在 3471 / 2195 行 | Phase 1 |
| 3   | 全量测试   | `failed = 0`                          | 🔴 111                 | Phase 0 |
| 4   | 反馈时长   | `unit < 60s` / `integration < 300s`   | 🔴 1295s               | Phase 0 |
| 5   | 数据源注册 | 只存在 1 处真相源                     | 🔴 4 处                | Phase 2 |
| 6   | 数据目录   | catalog 覆盖 100% 表                  | 🔴 0%                  | Phase 2 |
| 7   | API 契约   | OpenAPI↔前端客户端一致                | 🔴 无校验              | Phase 1 |
| 8   | 覆盖率     | `fail_under` 生效并逐阶段收紧         | 💭 阈值在注释里        | Phase 1 |
| 9   | 血缘纯度   | proxy/derived 不得冒充 raw（ADR-024） | 💭 文档有，无校验      | Phase 2 |

---

## 7. 立即建议的下一步（本周可做，低成本高回报）

1. **对 111 条失败做根因聚类**——预计 registry 漂移是最大一类，它同时是 P0-1 的修复。一次动作解决两个 P0。
2. **做一次覆盖率口径统一的全量基线**，拿到真实数字再谈阈值（现在的 4.9% 大概率不准，先别下结论）。
3. **先演示一次 ADR-033 的可行性**：从现有 4 处自动导出一份候选 registry 并 diff——如果 diff 干净，这个重构的风险就比想象中低得多；如果 diff 有冲突，那正好暴露了更多隐性漂移，血赚。

---

_本文档基于工作区静态分析与 2026-09-22 全量测试报告，所有量化数字可复现。建议 Phase 0 完成后回到本文校准数字与优先级。_
