# 现状架构健康审计（可扩展架构设计输入）

- 审计日期：2026-09-25
- 审计人：GStack Investigator
- 范围：`backend/`（Python FastAPI）+ `src/`（Vue3+TS），只读取证，未修改任何代码
- 基线：git branch `develop`，工作区干净（0 改动）

## 0. 取证基线（量级校准）

| 指标                            | 实测值                                                      |
| ------------------------------- | ----------------------------------------------------------- |
| `backend/src/apps/` 业务 app 数 | **26 个**（非 24）                                          |
| apps 生产代码总量               | **304,566 行 / 1,521 个 .py**                               |
| 最大 app                        | `crawler` 92,375 行 / 311 文件（占 30.3%）                  |
| 次大 app                        | `backtrader_engine` 40,933 行 / 276 文件（**无 DDD 分层**） |
| 后端生产 .py > 800 行           | **45 个**（最大 `uruguay_adapter.py` 3,471 行）             |
| 前端 .vue > 1000 行             | **0 个**（最大 979 行）                                     |
| SQLite 库文件                   | **49 个**，`data/` 合计 4.1G                                |
| 测试覆盖率                      | **6.18%**（`coverage.json`：6,183 / 100,065）               |

---

## 1. 模块耦合与边界真实度

### 1.1 🟢 无 app 级循环依赖（真实优点，别在目标架构里推翻）

用 Tarjan SCC 对 26 个 app 的 `backend.src.apps.X` import 做全量检测：

```
app 级循环依赖(SCC>1): 无
入度 top: market_data 5, backtest 4, backtrader_engine 2, crawler 2, trading 2, monitor 2
出度 top: strategies 4, market_data 4, workflow 3, system 3, backtest 2
```

同时不存在 `from ....` 四层以上相对导入越界（0 处），也不存在绕过包名前缀的裸名 import（0 处）。 **说明 DDD 大迁移（ADR-033 C1–C4）在模块边界层面是成功的**，这是目标架构可以继承的基础，不是待修债务。

### 1.2 🟡 跨 app 直连 import 116 条 / 21 对，其中 64 条未在白名单

`architecture_gate.py` 只卡「持久层内部模块」（`db_modules/database/orm/session/repositories/models`）这 6 个前缀，其余层（api/application/domain/infrastructure/services/adapters）**完全不设门禁**。实际测得非白名单边（剔除 ALLOWLIST 的 backtest→backtrader_engine 28、system→market_data 24）：

| 依赖边 | 条数 | 代表证据 |
| --- | --- | --- |
| workflow → strategies | 11 | `workflow/infrastructure/nodes/factor_analysis_node.py:19` → `strategies.infrastructure.factor_engine.analysis` |
| market_data → market_insight | 10 | `market_data/infrastructure/market_insight_service.py:15,19,23` → `market_insight.application.orchestrator/service` |
| strategies → backtest | 9 | `strategies/api/scoring_router.py:12` → `backtest.infrastructure.scoring_service` |
| strategies → market_data | 5 | `strategies/infrastructure/factor/analysis.py:106` → `market_data...easyxt.core.data_api` |
| business_crawler → crawler | 4 | `business_crawler/application/scheduler.py:1155-1156` → `crawler.cattle_global.domain.services` |
| performance → backtest | 3 | `performance/api/break_even_router.py:12` → `backtest.infrastructure.break_even_service` |
| market_data → business_crawler / trading / crawler | 各 2–3 | `market_data/api/beef/translate.py:31,50` → `business_crawler.infrastructure.config` |

趋势判断：`market_data` 正在成为**事实上的二传手 hub**（入度 5 / 出度 4），`api/beef/*` 是 ADR-033 物理迁入时把 legacy 跨域 import 一并搬过来的残留，属于「搬了代码没搬边界」。

### 1.3 🟠 ADR-033 路径锚点：门禁绿 ≠ 100% 遵守（存在扫描盲区）

`python backend/scripts/architecture_gate.py` 实测输出：

```
1. 路径推算（阻断）      : 0 违规
2. 跨上下文持久层（阻断）: 0 违规
3. app 分层（警告）      : 0 条
```

但读源码发现门禁 `iter_py(BACKEND_SRC)`，扫描根是 `backend/src` —— **`backend/main.py` 不在扫描范围内**。取证：

```python
# backend/main.py:27-33  ← 关卡看不到
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND = os.path.dirname(os.path.abspath(__file__))
for _p in (_ROOT, _BACKEND):
    if _p not in sys.path:
        sys.path.insert(0, _p)
```

按门禁自身判据（越界 ≥2 层推算）这应是违规项。同类遗留还有 16 处多层推算，典型： `industry_news_crawler/infrastructure/config.py:38` `parents[3]`、`industry_news_crawler/interfaces/cli.py:27`、`strategies/.../generate_alpha_factors.py:21`、`crawler/cattle_global/.../faostat_adapter.py:56`。另外全后端 `sys.path` 操作 **209 处**，其中 128 处在 `backtrader_engine/strategies`（vendored 模板，可豁免），但 `industry_news_crawler/interfaces/batch_crawl_verify.py:25`、`backtest/infrastructure/alphalens_engine.py:366-367` 属业务代码。

### 1.4 🟠 ADR 文本与现实漂移（会误导后续架构设计）

- ADR-025/026 称事件总线唯一真相源为 `backend.core.events`；实测该路径引用数 **= 0**，真实实现在 `backend/src/shared/core/events/`（`event_bus.py` + `models.py`）。前端 `src/shared/events` 确实已删除 ✅。
- ADR-034 明确「不做 PostgreSQL / 不做 timescaledb」，但代码里仍躺着 `backend/src/db/migrate_to_pg.py`（含 `sqlite3.connect` at :266）与 `backend/src/db/timescaledb_setup.py`。`backend/src/db/engine.py:9-14` 的 docstring 还在宣传「PostgreSQL 双轨模式 / Phase 8 生产级并发」。**死代码 + 过期文档会让人误判数据层可迁移性。**

**这个维度对可扩展性的实际约束**：模块边界（无环、分层齐全）已经可以支撑「按 app 拆进程」；真正的阻碍不是环依赖，而是**没有契约层**——26 个 app 之间靠 116 条直连 import 通信，一旦要拆服务，这 116 条边全部要重写成 API/事件，且当前门禁只覆盖其中 6 个模块前缀，无法阻止新增。

---

## 2. 单体装配复杂度

### 2.1 🔴 `router_registry.py` 是「伪自动发现」的注册表上帝文件

文件 docstring 自称「自动扫描、新模块无需改注册代码、符合开闭原则」（`router_registry.py:11-19`），但实现是四张硬编码表：

| 配置表                | 条目数                       | 位置                         |
| --------------------- | ---------------------------- | ---------------------------- |
| `_DDD_ROUTER_MODULES` | **66 个模块路径**            | `router_registry.py:123-188` |
| `_SKIP_ROUTERS`       | **39 个 (module, var) 组合** | `:238-281`                   |
| `_ROUTER_OVERRIDES`   | 11 个                        | `:196-236`                   |
| `_SKIP_MODULES`       | 13 个                        | `:90-104`                    |
| `_DOMAIN_FROM_PATH`   | 27 个域名映射                | `:285-313`                   |

`register_routers()` 只遍历 `_LEGACY_ROUTER_MODULES + _DDD_ROUTER_MODULES`（`:392`），**没有任何文件系统扫描**。所谓「自动发现」仅指模块内 `dir(module)` 找 `APIRouter` 实例（`:342-358`）。

### 2.2 🔴 路由装配失败是静默的

```python
# router_registry.py:325-334
except ModuleNotFoundError:
    logger.warning("[RouterRegistry] Module not found (stale registration?): ...")
    return []          # ← 继续启动
except Exception as exc:
    logger.error("[RouterRegistry] Failed to import %s: %s", ..., exc_info=True)
    return []          # ← 继续启动
```

任一业务 app 导入崩溃 → 该域路由整体消失，进程照常起来、`/health` 仍返回 200。**这是部署期最危险的失败模式：没有编译期/启动期的强制失败点。**

### 2.3 🟠 装配层混入了业务 DDL 与死代码

- `scheduler_init.py:99-101` 在启动路径里执行 `CREATE TABLE IF NOT EXISTS monitor_progress (...)` —— 业务建表混进 bootstrap 层，且与该表在 `industry_news_crawler/.../db_modules/monitor_db.py` 的另一处建表形成双写（见 §3.4）。
- `lifespan.py:110` `start_legacy_schedulers()  # ← 已禁用` 被注释掉，而 `_legacy_schedulers_started = False`（`:111`）使 `lifespan.py:127-131` 的 shutdown 分支成为**永不执行的死代码**；`scheduler_init.py` 340 行整体处于「保留但不调用」状态。
- 所有调度启动都包 `except Exception: logger.warning(...（可跳过）)`（`scheduler_init.py:63,80,97`），失败不阻断启动。

### 2.4 新增一个 app 的改动点清单（实测）

1. `backend/src/bootstrap/router_registry.py` → `_DDD_ROUTER_MODULES` 加模块路径
2. 同上 → `_DOMAIN_FROM_PATH` 加域名映射（否则域名 fallback 成 `key.capitalize()`）
3. 同上 → 若 router 无 prefix，加 `_ROUTER_OVERRIDES`；子路由需加 `_SKIP_ROUTERS`
4. `backend/src/bootstrap/lifespan.py` → 若需定时任务，`_register_legacy_tasks()` 里加 `init_*_scheduler(engine)`
5. `backend/src/db/db_init.py` / `backend/src/db/registry.py` → 注册新库
6. `backend/scripts/db_layout_check.py` → 联邦目录 + `data_class` 归类（否则门禁失败）
7. 前端 `src/api/` + `src/views/` + router

**至少 4 处必改（1/2/5/6），全部集中在 3 个 bootstrap 文件里，任何两个新 app 并行开发都会冲突在这几个文件上。**

**这个维度对可扩展性的实际约束**：装配是**中心化注册表 + 静默降级**，不是插件式自注册。每加一个域都要动 3–4 个共享文件，且失败不可见。这直接决定了「目标架构若继续单体，app 数量超过 ~30 后装配会成为变更瓶颈」。

---

## 3. 数据层可扩展性瓶颈

### 3.1 🔴 SQLite 主引擎使用 `StaticPool`：全进程一条连接

```python
# backend/src/db/engine.py:50-58
if _is_sqlite:
    _connect_args["check_same_thread"] = False
    _pool_class = StaticPool  # SQLite 单连接复用
    engine = create_engine(DATABASE_URL, connect_args=_connect_args, ...,
                           poolclass=_pool_class, pool_pre_ping=True)
```

`StaticPool` 把**同一个 DBAPI 连接**交给所有线程（FastAPI 线程池、`asyncio.to_thread` 默认执行器、APScheduler 线程）。叠加 `check_same_thread=False` 后没有序列化保护；同时 connect_args **未设置 `timeout`/`busy_timeout`**，SQLite 默认锁等待 5s 后抛 `database is locked`。这是当前最硬的并发天花板。

### 3.2 🔴 连接创建无统一收口：304 处裸 `sqlite3.connect`，连接工厂仅 22 个文件使用

| 项 | 数量 | 说明 |
| --- | --- | --- |
| `sqlite3.connect(` | **304 处 / 148 文件** | 其中 crawler 占 225 |
| 使用 `connection_factory` 的文件 | 22 | 收口率 ≈ 15% |
| `PRAGMA journal_mode=WAL` | **98 处** | 每个模块各设各的 |
| `PRAGMA busy_timeout` | **18 处**（值不统一：15000/30000/60000） | 304 处连接里绝大多数**没有**设 |

后果：连接参数（WAL、超时、隔离级别）按文件而异，无法统一调优；任何一次「加 WAL / 调超时」的改进都要改 98/18 个地方。

### 3.3 🔴 逐行提交，无批量写路径

- `.commit()` 调用 **542 处** vs `executemany` **20 处**（≈ 27:1）
- 没有 `BEGIN IMMEDIATE` 显式事务包装；SQLite DDL 不在隐式事务内（历史坑，现状未收敛）

在 `market_prices.db` 822MB / `cattle_fao.db` 592MB / `mooket_products.db` 501MB 的量级下，爬虫高频写入是「每条记录一次 fsync 级提交」，回测批量读写与在线查询**共用同一库、同一连接、同一锁**，没有读写分离，没有独立回测库，没有批量提交通道。

### 3.4 🔴 同名表多处建表：214 处 DDL 散在 94 个文件

```
DDL 中出现的表名总数: 148；在 >=2 个文件中建表的表名数: 20
fetch_state              24 处（argentina_ipcva / argentina_mag / australia_abs / ... 各自建）
products                  5 处
prices                    4 处
monitor_progress          2 处（industry_news_crawler db_modules + bootstrap/scheduler_init.py）
wasde_data                2 处（handlers/wasde_handler.py + collectors/wasde_collector.py）
operation_logs/login_logs 2 处（shared/core/logs.py + shared/repositories/logs_repository.py）
```

24 个 adapter 各自 `CREATE TABLE IF NOT EXISTS fetch_state` —— 并发启动时是典型的 schema 竞态；且任一处列定义不同步，后建者静默失败，最终 schema 取决于「谁先跑」。

### 3.5 🟡 库数量与容量

49 个 .db（已核实），`data/` 4.1G；`cattle_global/` 2.0G、`app/` 892M、`crawler/` 700M、`grace/` 571M。存在 `-wal`/`-shm` 对 20 组（说明并发写活跃）。`data/cattle_fao.db`、`data/cattle_mexico.db`、`data/cattle_paraguay.db` 为 0 字节空库（与 `data/cattle_global/cattle_fao.db` 重复命名，属迁移残留）。

**这个维度对可扩展性的实际约束**：SQLite 单写者 + StaticPool 单连接 + 逐行提交，三者叠加意味着**写入吞吐上限被锁死在单连接串行提交**，爬虫并发度再高也只能排队。量化回测的大批量读写会直接阻塞在线查询（同库同连接）。这是「要不要上 PostgreSQL」之外更前置的问题——**即使继续用 SQLite，仅把 StaticPool 换成带 busy_timeout 的 per-thread 连接 + 批量事务，就能拿到数倍吞吐**。

---

## 4. 技术债量化

### 4.1 🟢 前端巨文件已真实清零（值得确认的成绩）

`node scripts/frontend_gate.mjs` 实测：

```
1. 巨型文件        : 0 处
2. 共享目录分裂     : 0 处
3. views 越层调用  : 0 处
4. 源码树数据文件    : 0 处
✅ 无新增违规（存量 0 处已冻结）
```

基线已从 19 降到 0，且**是真清零不是基线豁免**：全量 `find src -name "*.vue" | wc -l` 排序后最大 979 行（`market-analysis/.../BeefSetArbitrageChart.vue`），无一越过 1000。`shared/` 与 `_shared/` 并存问题已解决。

但 `.ts` 未纳入 1000 行门禁，实测已有逼近者：`forms.test.ts` 1149（测试，门禁阈值 1500）、`echarts/candlestick.ts` 984、`climate-base.ts` 966、`market-sktime.ts` 945。

### 4.2 🟠 `any` 扩散：768 处（非测试代码）

```
src/views/market-analysis      382  ← 单点集中
src/utils/cattle-global         92
src/views/system                81
src/views/quant-analysis        69
src/components/core             21
其余 <20
```

`scripts/check-new-any.mjs` 存在，但需要 `--cached` 或 `--base <ref` 参数才跑（`node scripts/check-new-any.mjs` 裸跑只打印 usage），**CI 中是否真实生效需确认**。

### 4.3 🟠 后端巨文件：45 个生产 .py > 800 行

Top：`uruguay_adapter.py` 3471、`beeftochina/crawler.py` 1926、`easyxt/.../data_api.py` 1851、`climate_adapter.py` 1707、`japan_estat.py` 1647、`rss_spider.py` 1508、`base_collector.py` 1369、`business_crawler/application/scheduler.py` 1329、`cpi_engine/engine.py` 1306、`shared/core/permissions.py` 1110、`shared/core/logs.py` 966、`iam/infrastructure/repositories.py` 956。**无对应巨文件门禁**（前端有，后端没有）。

### 4.4 🔴 未被 ADR 收敛的「第三套写法」

后端同时存在三套持久层写法：

| 写法 | 位置 | 引用广度 |
| --- | --- | --- |
| ① DDD 四层（api/application/domain/infrastructure） | `apps/*/` | 24/26 个 app 具备 |
| ② 中央共享 ORM 模型层 | `backend/src/db/`（36 文件，含 `models/` 29 个模型） | **109 个文件引用** |
| ③ Facade 层 | `backend/services/`（3 个 facade，183 行） | 15 个文件引用 |

`industry_news_crawler` 内部同时有 `domain/` 与 `infrastructure/persistence/db_modules/`（旧 CS 层）+ `orm.py` + `session.py`。 `market_data/api/beef/*` 是 legacy 路由物理迁入，写法与同 app 内 DDD controller 完全不同。 `backtrader_engine` 40,933 行 / 276 文件 / 121 个策略脚本，**零分层**，门禁已用 `VENDORED_APPS` 豁免。

### 4.5 🟡 重复代码热点

同名函数定义跨文件数（生产代码，排除 `_` 前缀）：`notify_order` 118、`stop` 71、`load_config` **62**、`notify_trade` 53、`to_dict` 47、`get_strategy_params` 35、`get_param_schema` 25、`main` 24、`get_by_id` 23。其中 `notify_order/notify_trade/get_strategy_params/get_param_schema` 主要来自 121 个 backtrader 策略模板（模板化重复，可用代码生成治理）；`load_config` 62 处是真重复。

### 4.6 🔴 覆盖率 6.18%

`coverage.json`（2026-09-25 01:06）：covered 6,183 / num_statements 100,065 / missing 93,882。后端 45 个 >800 行文件 + 304 处裸 SQL + 214 处散落 DDL，在 6% 覆盖率下**任何重构都不可验证**。

**这个维度对可扩展性的实际约束**：前端质量门禁是**健康且有效**的（可作为后端门禁的模板）；后端则是「无巨文件门禁 + 三套持久层并存 + 6% 覆盖率」。这决定了**目标架构的第一批工作必须是「加门禁 + 补测试」，而不是「拆服务」**——没有测试网的拆分等于裸奔。

---

## 5. 运行时与部署风险

### 5.1 🔴 单进程 uvicorn + APScheduler 与 API 共享事件循环

- 部署形态：`backend/start_simple.py:29-35` `uvicorn.run("backend.main:app", ...)`，**未传 `workers`**；`docker-compose.yml:87-95` 单 `backend` 容器，无 replicas。→ **1 进程 1 worker**。
- 调度器：`backend/src/bootstrap/scheduler_engine.py:23,37` 使用 **`AsyncIOScheduler`**（不是 BackgroundScheduler），即定时任务跑在 uvicorn 的同一个 asyncio 事件循环上。

已做的隔离只覆盖部分任务：

| 任务 | 注册位置 | 隔离方式 |
| --- | --- | --- |
| `cattle_global_daily_fetch`（每日全量采集，最重） | `scheduler_init.py:167` `async def` → `:190` 直挂 | ❌ **无隔离，直接占事件循环** |
| `cattle_global_freshness_scan` | `scheduler_init.py:218-236` | ✅ `asyncio.create_subprocess_exec` |
| `logs_retention_weekly` | `scheduler_init.py:296-333` | ✅ 子进程 |

`scheduler_init.py:205-207` 与 `:265-270` 的注释明确写着「用子进程执行避免阻塞 AsyncIOScheduler 事件循环」——**团队已知该风险，但只对两个轻量任务做了隔离，最重的全量采集反而裸奔**。`cattle_global` 内部虽大量使用 `asyncio.to_thread`（78 处）避免单调用卡顿，但 `to_thread` 用的是**默认执行器**（线程数 = min(32, cpu+4)），多源并发采集会打满线程池，进而饿死 API 侧自己的 `to_thread` 调用。

### 5.2 🟠 调度器无持久化：无 jobstore

`scheduler_engine.py:37-43` 只配了 `timezone/job_defaults`，**未配置 `jobstores`** → 默认 `MemoryJobStore`：进程重启后所有任务定义丢失（靠启动时重新注册，无执行历史/无错过补偿的持久记录）。`max_instances=1`、`coalesce=True`、`misfire_grace_time=300` 三项配置合理 ✅。

### 5.3 🟢 已有降级/背压/幂等构件（覆盖不均）

| 构件 | 位置 | 实测覆盖 |
| --- | --- | --- |
| 限流 | `middleware/rate_limit.py`，`app_factory.py:107` | 全局挂载 ✅ |
| 幂等 | `middleware/idempotency.py`，`app_factory.py:93` | 写接口 `X-Idempotency-Key`，Redis/内存双存储 ✅ |
| 熔断 | `shared/core/circuit_breaker.py` + `circuit_breaker_manager.py` | 仅 **9 个文件**使用（monitor/system/trading/safe_http） |
| 超时 | `requests` 调用 20 处中 18 处带 timeout | 基本合格 ✅ |
| 爬虫重试 | `crawler/cattle_global/infrastructure/` 82 处 retry/tenacity/backoff | 有 ✅ |

问题在于**熔断只在 9 个文件落地**，爬虫 adapter 层（最需要熔断的外部依赖方）未见使用。

### 5.4 🟡 7×24 爬虫的失败重试与幂等

有重试（82 处），但幂等依赖 `fetch_state` / checkpoint 表 —— 而该表在 **24 个文件各自 `CREATE TABLE IF NOT EXISTS`**（§3.4），即「幂等基石本身的 schema 是不确定的」。任务层幂等：`handle_async` 有并发控制（已运行则 409，`handlers/__init__.py:296-300`）✅，但**进程重启后跨越任务边界的幂等无保障**（jobstore 为内存）。

### 5.5 🟠 优雅关闭有隐患

`lifespan.py:83` `_scheduler_engine.shutdown(wait=True)` —— 关停时等待正在跑的任务；配合「全量采集在事件循环内」，`wait=True` 可能在滚动发布时把停机拖到分钟级。

**这个维度对可扩展性的实际约束**：单进程 + 同事件循环意味着**「爬虫」和「API」在资源上无法隔离，任何一边打满都会直接拖垮另一边**。这是当前架构最硬的运行时天花板，且**不需要拆微服务就能缓解**（把重任务从事件循环挪到独立 worker 进程/队列即可）。

---

## 6. 可观测性与运维

### 6.1 🟢 健康检查端点覆盖良好

`system/api/health.py`：`/health`(54) `/healthz`(69) `/ready`(78) `/readyz`(96) `/full`(105) `/features`(130) —— 6 个端点，含 readiness 与 full 深度检查 ✅。另有 APScheduler 定时 `_health_check_task`（`lifespan.py:166-190`）主动探活网关与数据库注册表。

### 6.2 🟠 日志三键有，但结构化日志几乎没落地

| 项 | 数量 |
| --- | --- |
| `request_id` | 102 处 |
| `trace_id` | 57 处 |
| `tenant_id` | 59 处 |
| `structlog` 使用文件 | **5 个**（`app_factory.py`、`structured_logging.py`、3 个 middleware） |
| `logging.getLogger` 文件 | 603 |
| **`print(` 生产代码（非测试）** | **879 处** |

即：三键由 `RequestIdMiddleware`/`Timing`/`Logging` 三个中间件注入（框架层有），但**业务层 603 个文件用标准 logging、879 处直接 print**，structlog 只在 5 个文件里。print 的输出不进 `system_logs` 表、不带三键、不受 level 控制 —— 这就是「线上出事只能翻日志」的具体成因：**不是没日志，是结构化日志只覆盖了中间件这一层，业务层全是自由文本。**

### 6.3 🟠 指标：有 Prometheus 基建，暴露面窄

`prometheus` 相关仅 8 个文件：`shared/core/prometheus_metrics.py`、`metrics.py`、`middleware/timing.py`、`events/event_bus.py`、`tasks/task_queue.py`、`circuit_breaker.py`、`logging_middleware.py`、`monitor/api/controllers.py`。 `shared/metrics/` 目录下**只有 `finance_metrics.py` 一个文件**（ADR-027/031 迁移后未继续扩展）。后端 45 个巨文件、304 处 SQL、214 处 DDL —— **无慢查询指标、无 SQL 耗时直方图、无锁等待计数**（而锁等待正是 §3 的核心风险）。

### 6.4 🟡 告警：事件总线自检默认非严格

`lifespan.py:88-97`：

```python
try: assert_required_subscriptions()
except RuntimeError as _sub_err:
    if os.environ.get("EVENTBUS_STRICT") == "1": raise
    logger.error("事件总线启动期自检未通过（pilot 继续启动）: %s", _sub_err)
```

默认 `EVENTBUS_STRICT` 未设 → 关键事件无 handler 时**只记 ERROR 不中止**，与 §2.2 的路由静默降级是同一类问题。

**这个维度对可扩展性的实际约束**：健康检查是合格的，但**排障链路在业务层断掉**（879 处 print、structlog 仅 5 文件、无 SQL/锁指标）。一旦按目标架构拆分或扩容，节点数上升后「翻日志」的成本会线性放大为不可运维。

---

## Top 10 技术债清单

排序 = 对可扩展性的阻碍程度 × 修复成本（阻碍高且成本低者优先）

| # | 问题 | 定级 | 证据 | 影响 | 建议修法 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | SQLite 主引擎 `StaticPool` 单连接 + 无 busy_timeout | 🔴 | `backend/src/db/engine.py:50-58` | 全进程共用一条连接，并发写排队/锁超时；这是写入吞吐硬顶 | 改为 per-thread 连接（`NullPool` 或线程局部 session）+ `connect_args={"timeout":30}` + 启动设 `PRAGMA busy_timeout=30000, journal_mode=WAL`；回测/批量走独立连接与显式事务 | 2–3 人日 |
| 2 | 最重的定时任务（cattle_global 全量采集）直挂 AsyncIOScheduler，与 API 同事件循环 | 🔴 | `scheduler_init.py:167,190`（对比同文件 `:218`/`:296` 已用子进程） | 7×24 采集期间 API 延迟飙升甚至不可用；单进程无隔离 | 统一改为「投递到独立 worker 进程/队列」（项目内已有 `shared/core/tasks/task_runner.py`），或同 freshness_scan 一样走 `create_subprocess_exec` | 3–5 人日 |
| 3 | 连接创建无收口：304 处裸 `sqlite3.connect` / 98 处 WAL / 18 处 busy_timeout | 🔴 | `grep -rn "sqlite3.connect(" backend/src` = 304；`connection_factory` 仅 22 文件 | 任何数据层调优都要改 100+ 处；参数不一致导致不可预期的锁行为 | 强制所有连接走 `apps/crawler/infrastructure/db/connection_factory.py`（提升到 `shared/`），加门禁禁止裸 `sqlite3.connect` | 5–8 人日（可分批） |
| 4 | 覆盖率 6.18%，重构不可验证 | 🔴 | `coverage.json`：6,183 / 100,065 | 后续任何架构演进都是裸奔；45 个巨文件 + 304 处 SQL 无网 | 先补「装配 + 数据层 + 调度」三条主链路的冒烟/契约测试到 40%，再谈拆分 | 10–15 人日（持续） |
| 5 | 逐行提交：542 处 `.commit()` vs 20 处 `executemany` | 🔴 | 全量统计 | 爬虫高频写与回测批量写吞吐被 fsync 次数锁死；阻塞在线查询 | 引入 Unit of Work / 批量事务包装器；写路径默认 `executemany` + 每 N 行或每源提交一次 | 5 人日（按 app 分批） |
| 6 | 同名表多处建表（214 处 DDL / 94 文件；`fetch_state` 24 处） | 🔴 | 自建表扫描脚本输出 | 并发启动 schema 竞态；幂等基石 schema 不确定 | 建表收敛到唯一 migration 入口（`db_init.py` / registry），加门禁禁止业务代码 `CREATE TABLE`；`ddl_drift_check.py` 提为 CI 阻断 | 4–6 人日 |
| 7 | 路由注册表为硬编码「伪自动发现」+ 导入失败静默降级 | 🔴 | `router_registry.py:123-188`(66 项)、`:325-334` | 新增域必改 3–4 个共享文件（并行开发冲突）；app 崩了路由消失但健康检查仍绿 | 改为真·包扫描（importlib pkgutil + `__router_meta__`），或保留清单但把导入失败升级为启动中止（可配 `STRICT_ROUTERS`） | 3–4 人日 |
| 8 | 三套持久层写法并存（apps DDD / 中央 `src/db` 109 引用 / `backend/services` facade） | 🟠 | 各 app 画像表；`backend/src/db/models/` 29 模型 | 新人无法判断「该写哪」；跨 app 数据契约无法界定，拆服务时 109 处引用全要改 | 明确「共享内核 vs 领域私有」边界：跨 app 复用的表留在 `shared/repositories`，领域表下沉到各自 app；`src/db/models` 定为过渡期兼容层并限期清理 | 8–12 人日 |
| 9 | 可观测性断层：879 处 `print()` / structlog 仅 5 文件 / 无 SQL 与锁指标 | 🟠 | `grep print(` 879；structlog 5 文件；prometheus 8 文件 | 出事只能翻日志；锁等待（核心风险）零可见性 | 加 lint 规则禁 `print`（CI 阻断）；业务层 logger 统一注入三键；补 SQL 耗时 / 锁等待 / 任务执行时长三个指标族 | 5 人日 |
| 10 | 死代码与 ADR 漂移：`migrate_to_pg.py`、`timescaledb_setup.py`、`backend.core.events` 引用 0、lifespan 死分支 | 🟠 | `backend/src/db/migrate_to_pg.py:266`；`grep backend.core.events` = 0；`lifespan.py:110-111,127-131` | ADR-034 已否决 PG/Timescale 但代码仍宣传双轨；会误导目标架构选型 | 删除两个 PG/Timescale 脚本并同步修正 `engine.py:9-14` docstring；ADR-025/026 路径更正为 `backend.src.shared.core.events`；清理 lifespan 死分支 | 1–2 人日 |

---

## 附录 A：与 gstack-qa-lead 交叉复核后的修正（2026-09-25）

**A.1 修正：门禁「绿」不等于「被强制执行」——CI 处于休眠状态**

独立取证（Grep 全 `.github/` 目录 + 读 `.git/config` / `.git/packed-refs`）：

| 门禁 | 是否接入 CI | 证据 |
| --- | --- | --- |
| `architecture_gate.py` | ❌ **未接入** | `.github/` 全目录 0 处引用；仅在 `package.json:54` `gate:backend` |
| `frontend_gate.mjs` | ✅ 已接入 | `.github/workflows/ci.yml:99` |
| `db_layout_check.py` | ✅ 已接入 | `.github/workflows/ci.yml:151`（job `db-federation`） |
| `ddl_drift_check.py` | ✅ 已接入 | `.github/workflows/ci.yml:155` |

但**接入 ≠ 运行**：`.git/config` 无任何 `[remote]` 段；`.git/packed-refs` 仅一行 `refs/heads/develop`；`git tag` 为空（0 个）。即**无远端、无 main 分支、无 tag**，11 个 workflow 从未被触发过（ci.yml 触发条件 `push: [main, develop]` / `PR: [main]`）。

→ 结论修正：本报告 §1.3 的「门禁 0 违规」与 §4.1 的「前端门禁全绿」均为**本地一次性快照**，不构成持续执行的契约。目标架构里任何「靠门禁守住边界」的设计，都必须先解决 CI 不落地的问题。

**A.2 修正：DDL 漂移检查的覆盖面只有 22/49，且漏掉的正是最大的库**

`backend/scripts/ddl_drift_check.py:44-48`：

```python
AUDITED_DB_GLOBS: tuple[str, ...] = (
    "data/app/logs.db",
    "data/app/unified.db",
    "data/cattle_global/*.db",
)
```

受审 = 1 + 1 + 20（`data/cattle_global/` 下 20 个）= **22 / 49**。未受审的 27 个包含： `data/app/market_prices.db`（822,018,048 B / 783.94 MB，catalog 登记，全仓最大）、 `data/crawler/*.db`（6 个，含 `mooket_products.db` 501MB）、`data/*.db` 根级 4 个、 `data/app/` 其余 15 个。

**交叉印证**：`market_prices.db` 内含 `prices`（881,505 行）与 `products` 两表 —— 正是 §3.4 里重复建表数排名第 2、第 3 的表名（`prices` 4 处 / `products` 5 处）。**最大的库 + 重复度最高的表名，恰好都在 DDL 漂移审计之外**，这是加新国家/新数据源时的最高风险区。

**A.3 数据校准**

`data/db_catalog.json:663-666` 登记 `market_prices.db` = 822,018,048 B / 783.94 MB，mtime `2026-09-24T08:47:42`；实测当前 822,632,448 B（48 小时内仍增长）。catalog 登记的 49 库 / 3.30 GB 与 `du -sh data/` = 4.1G 的差额 = catalog 未覆盖的 WAL/SHM + 非 .db 资产（如 `data/grace/` 571M）。**catalog 需定期重扫，否则容量规划会失真。**

### 附带确认的「健康项」（目标架构应继承，勿推翻）

- 🟢 **无 app 级循环依赖**（Tarjan SCC 检测，26 个 app）
- 🟢 **前端 4 项门禁全绿、基线 0**：.vue >1000 行 = 0（真实清零）、`shared/_shared` 分裂 = 0、views 越层 = 0、源码树 .db = 0
- 🟢 **ADR-033 在 `backend/src` 范围内 0 越界违规**；遗留 `src/shared/events` 已删除
- 🟡 `db_layout_check.py` 4 条库布局规则本地全部通过（**但 CI 休眠，见附录 A.1**）
- 🟢 健康检查 6 端点 + 限流 / 幂等 / 熔断构件已就位
- 🟢 重试机制在爬虫侧有 82 处落地；`requests` 超时基本合格
