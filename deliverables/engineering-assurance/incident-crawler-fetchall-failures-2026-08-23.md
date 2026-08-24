# 事故响应报告：Crawler Console「一键更新全部数据源」4 源失败排查

**日期**：2026-08-23 **工作流**：工作流 3（事故响应） + 工作流 1（综合代码审查） + 测试覆盖评估 **参与成员**：Cody（代码审查师）/ Rex（SRE 工程师）/ Tessa（测试专家）/ Zhen（主理人·编排汇编）

---

## 📌 TL;DR（执行摘要）

- **实际运行结论**：2026-08-23 23:20 触发 fetch-all，44 源全部跑完（耗时约 26 分钟），**40 成功 / 4 失败**。失败源：brazil（600s 超时）、uruguay（13 errors）、grain_futures（11 errors）、ams_lmr（31025 errors）。
- **4 个失败根因已全部实锤**：ams_lmr 是**确定性代码 bug**（USDA slug 2656 字段 `report_date_end` 未适配）；uruguay 是 SQL 列数不匹配 bug + INAC 网站 Playwright 超时；brazil 是 async 内同步阻塞导致 600s 超时；grain_futures 是并发环境时序失败（单独跑成功）。
- **架构级缺陷 2 个**：① fetch-all 串行锁 Bug（`_SOURCE_META` 缺 `db_path` → 44 源共用一把锁，名义并行实际完全串行）；② crawl_log 表 0 行（只有读端无写端，前端日志面板不可用）。
- **排除项已核实**：35 个源因更新窗口未到被正确 skip（0 rows 完成属正常机制，非故障）；wasde 上游无新数据（表已有 30888 行最新至 2026-12-10）。
- **严重度分布**：🔴严重 4 项 / 🟠高 4 项 / 🟡中 3 项 / 🟢低 1 项。整体事件 **SEV2**（4/44 失败，无数据损坏）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                          |
| ---------- | ----------------------------------------------------------------------------- |
| 整体评级   | 🔴 不通过（一键更新未达到全源可更新目标）                                     |
| 阻塞项数量 | 4 个采集失败 + 2 个架构级缺陷                                                 |
| 关键行动项 | 10 条（见行动清单）                                                           |
| 建议下一步 | 先修 ams_lmr 字段适配 + brazil 超时（P0），再修串行锁（P1），补契约测试防复发 |

---

## 🚨 事故时间线（实测）

| 时间 (UTC+8)      | 事件                                                                    |
| ----------------- | ----------------------------------------------------------------------- |
| 23:20             | 触发 `POST /api/v1/cattle-global/fetch-all`，jobId=3e13f0b7955d         |
| 23:20:51          | argentina 完成（49 rows）                                               |
| 23:20:51~23:30:51 | brazil 独占 600s → 超时失败（**证明串行锁**：其他 42 源全程无状态）     |
| 23:30:51~52       | usa/australia/canada/europe/new_zealand 同一秒内完成（窗口 skip，正常） |
| 23:30:52~23:38:15 | uruguay 独占 ~7.5min → 13 errors 失败                                   |
| 23:38:28          | grain_futures 11 errors 失败                                            |
| 23:39:58          | ams_lmr 31025 errors 失败                                               |
| 23:46:30          | 全部 44 源跑完，40 成功 / 4 失败，总耗时 ~26min                         |

## 📊 影响范围

| 受影响 DB | 受影响内容 | 影响程度 |
| --- | --- | --- |
| cattle_usa.db | ams_lmr 增量缺失（历史 81238 行仍在，checkpoint 停在 8/2，表数据至 8/21） | 🟠 高 |
| cattle_brazil.db | 本次更新未完成（cepea 最新 2026-07-04，滞后 3 周） | 🟠 高 |
| cattle_uruguay.db | 周度屠宰/屠宰率未更新（inac 最新 2026-08-15） | 🟡 中 |
| cattle_climate.db | grain_futures 本周数据缺失（表最新 2026-08-21，已由单独跑补上 11 行） | 🟡 中 |
| unified.db | crawl_log 表 0 行 → 前端采集日志面板永远空白 | 🟠 中（观测缺失） |
| 前端控制台 | 失败源卡片显示 failed；全量更新慢（26min 而非理论 5-10min） | 🟡 中 |

---

## 🎯 SEV 评级（Rex 分诊）

| 对象          | SEV      | 理由                                                       |
| ------------- | -------- | ---------------------------------------------------------- |
| 整体事件      | **SEV2** | 4/44 源失败 + 2 架构缺陷；无数据损坏，40 源正常，未达 SEV1 |
| brazil        | **SEV2** | 核心数据源外部超时，无 workaround                          |
| ams_lmr       | **SEV2** | 确定性代码 bug，31025 errors 无 workaround                 |
| uruguay       | **SEV3** | 局部功能受损，可重试/workaround                            |
| grain_futures | **SEV3** | 并发时序问题，单独跑可恢复                                 |

---

## 🔍 审查发现（按严重度排序，Cody 产出）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 正确性 | `_base_repositories.py` `_SOURCE_META`（缺 db_path 字段） | **fetch-all 串行锁 Bug**：`_get_semaphore()` 读 `_SOURCE_META[name].get("db_path","unknown")`，但元数据无 db_path → 44 源全部返回 "unknown" → 共享同一把 asyncio.Lock → 完全串行 | 方案 B：用 `settings.DB_PATHS` 动态解析 db_path 做锁 keying；同时删除 `_fetch_one` 内层重复加锁（`_get_semaphore` 已锁，内层又锁真实 db_path，防死锁） |
| 2 | 🔴严重 | 正确性 | `usda_ams_lmr.py` `_insert_cattle_price`（~line 740） | **ams_lmr slug 2656 字段未适配**：API 返回 `report_date_end`（无 `report_date`）→ 31025 行 `Missing report_date` 全部计为 errors | 在 `_insert_cattle_price`/`_fetch_single_lmr_report` 对 `report_date`/`report_date_end` 做兼容；slug 2656 是**日度成交量数据**，语义上应独立成表而非写入 `ams_lmr_cattle_prices` 价格表 |
| 3 | 🔴严重 | 性能 | `b3_beef_stocks_adapter.py:78` + `brazil_collector.py` | **brazil 600s 超时**：async 函数内同步 `requests.get`/`time.sleep`/yfinance 阻塞 event loop；6 个 adapter 串行，慢请求叠加超 600s | 同步调用改为 `asyncio.to_thread` 或 aiohttp 异步化；brazil 子模块拆分独立超时，避免单源拖垮全链路 |
| 4 | 🔴严重 | 正确性 | `uruguay_adapter.py` `_insert_rows`（~line 511-531） | **fetch_state 7列/6值 SQL bug**：INSERT 未给全列清单，与建表列数不匹配 → 周度 3 表写入失败 | 用显式列清单 INSERT（列出全部列名）；Tessa 补充发现 fetch_state 实际有 3 套 schema（7列/6列/v2），需统一迁移 |
| 5 | 🟠高 | 正确性 | `grain_futures_adapter.py`（DDL 6列 vs INSERT 7列） | **grain_futures DDL/INSERT 列数矛盾**：自身 CREATE TABLE 6 列但 INSERT 传 7 值含 `last_data_date` → 依赖建表顺序侥幸成功，fetch-all 并发下失败 | 统一 DDL 与 INSERT 列清单；yfinance 同步调用改 `asyncio.to_thread` |
| 6 | 🟠高 | 性能 | `uruguay_adapter.py`（Playwright 部分） | **INAC Playwright 点击超时 30s×13 panel**：网站响应慢/反爬 | 超时延长 + 重试 + 降级为静态 xlsx 下载（INAC 有公开下载入口） |
| 7 | 🟠高 | 可维护性 | `crawl_health_handler.py`（仅读端） | **crawl_log 无写端**：`CrawlLogRepository` 有 save_log 但 fetch 管线无调用方 → 表 0 行，前端日志面板不可用 | 在 `domain/services.py fetch_source` 完成/失败处调用 `save_log` 写日志 |
| 8 | 🟠高 | 安全 | `b3_beef_stocks_adapter.py`（AlphaVantage key） | **API key 明文硬编码**在源码中 | 移入 `.env` 经 `_load_env()` 读取 |
| 9 | 🟡中 | 可维护性 | `services.py` `_get_semaphore`（~line 131） | **命名误导**：名为 semaphore 实为 asyncio.Lock（并发度 1），与内层 `get_db_path` 锁两套 keying | 统一命名与锁策略 |
| 10 | 🟢低 | 可维护性 | `.env` NASS key | USDA NASS quickstats 仍 401（key 未生效或域名问题），需确认 key 有效性 | 人工核验 NASS key |

## 🏗️ 架构影响评估

**串行锁 Bug 是全链路最严重问题**：44 源共用一把 `"unknown"` 锁，导致：

- fetch-all 名义并行（`asyncio.create_task` × 44）实际完全串行（时间线铁证：brazil 独占 10min，之后 5 源同一秒完成）；
- 单源失败（如 brazil 超时）会阻塞后续所有源；
- 总耗时 26min，若正确并行（按 DB 分组：同 DB 串行、跨 DB 并行）可压缩至 5-10min；
- brazil 的同步阻塞还会卡住整个 event loop，间接导致 grain_futures 的 yfinance 调用失败（单独跑成功证明）。

**修复后预期**：44 源并行（按 16 个独立 DB 分锁），brazil/uruguay 慢源独立超时管理，全链路耗时大幅下降，单源失败不再拖垮全局。

## 🧪 测试覆盖评估（Tessa 产出）

**现有覆盖**：registry 完整性、BaseCollector 断点/错误传播、adapter 纯函数（climate/mars/ers）、API 端点可达性。**缺口**（6 项）：

| 缺口 | 对应事故 | 应补测试 | 类型 | 优先级 |
| --- | --- | --- | --- | --- |
| G1 ams_lmr 字段契约 | 事故 4 | mock API 响应含/不含 report_date 两分支 | 单元 | **P0** |
| G2 fetch_state 列契约 | 事故 2 | 全 adapter 扫描 meta 测试 + INSERT 列断言 | 单元 | **P0** |
| G3 fetch_all 并发锁 | 事故 5 | 验证同 DB 串行 / 跨 DB 并行 | 集成 | **P0** |
| G4 brazil 聚合超时 | 事故 1 | 子模块超时 + 聚合总超时 | 集成 | P1 |
| G5 grain_futures to_thread | 事故 3 | 结构断言（同步调用必须 to_thread） | 单元 | P2 |
| G6 crawl_log 写端 | 事故 6 | 采集完成/失败后日志行断言 | 集成 | P1 |

**回归拦截分析**：G1/G2/G3/G6 为高拦截（确定性、廉价）；G4/G5 依赖 mock 计时易 flaky 为中低拦截。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修复 ams_lmr slug 2656 字段适配（report_date_end 兼容 + 独立成交量表评估） | 后端开发 | P0 | 24h |
| 2 | 修复 brazil 同步阻塞（to_thread/aiohttp 异步化 + 子模块独立超时） | 后端开发 | P0 | 24h |
| 3 | 修复 fetch-all 串行锁（`_SOURCE_META` 补 db_path / 用 settings.DB_PATHS 解析 + 删除内层重复锁） | 后端开发 | P1 | 48h |
| 4 | 修复 uruguay fetch_state 列数 bug（显式列清单 + 统一 3 套 schema 迁移） | 后端开发 | P1 | 48h |
| 5 | 补 G1/G2/G3 契约测试（ams_lmr 字段 / fetch_state 列 / 并发锁） | 测试 | P0 | 48h |
| 6 | crawl_log 写端接入（fetch_source 完成/失败写日志） | 后端开发 | P1 | 1 周 |
| 7 | uruguay Playwright 超时延长 + 重试 + 静态 xlsx 降级 | 后端开发 | P1 | 1 周 |
| 8 | grain_futures DDL/INSERT 列统一 + to_thread | 后端开发 | P2 | 1 周 |
| 9 | AlphaVantage API key 移入 .env | 后端开发 | P2 | 1 周 |
| 10 | 修复后重新触发 fetch-all 压测（验证并行生效 + 4 源全绿） | SRE/测试 | P1 | 修复后 |

## ⚠️ 待完善 / 已知局限

- **数据源外部因素**（已排除，非本事故）：FAOSTAT fenixservices API 超时（网络）；INAC 网站响应慢（Playwright 超时主因之一）；NASS key 401 需人工核验。
- **更新窗口机制**：35 个源今日窗口外被 skip 属**设计行为**，但前端卡片对 skip 只显示 "OK: 0 rows"，与真实失败难以区分——建议前端区分 skip/failed/无新数据三种状态。
- **crawl_log 面板**：修复写端后，历史 0 行属正常（之前从未写入），前端需展示空态。
- wasde/grain_futures 的 0 rows 已在数据层面核实为上游无新数据（非故障）。

## 📚 数据来源 & 成员产出索引

- **主理人（Zhen）实测**：fetch-all 实际触发（jobId=3e13f0b7955d）、44 源时间线、单源复现（ams_lmr 31025/uruguay 13/grain_futures 11/wasde 0）、数据层核实（各 DB 最新日期）、网络与代理探测、crawl_log 0 行确认、串行锁时间线铁证。
- **Cody（代码审查师）**：10 项发现表 + 必改清单（含 4 个失败源根因 + 串行锁 + crawl_log + AlphaVantage key 安全项）。
- **Rex（SRE 工程师）**：SEV 评级（整体 SEV2）、影响范围、恢复优先级（P0=ams_lmr+brazil）、10 条行动项、7 条预防措施、用户状态更新模板。
- **Tessa（测试专家）**：现有覆盖盘点、6 项测试缺口映射（G1-G6）、回归拦截分析、P0 优先级；附加发现 fetch_state 3 套 schema、grain_futures DDL/INSERT 矛盾。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
