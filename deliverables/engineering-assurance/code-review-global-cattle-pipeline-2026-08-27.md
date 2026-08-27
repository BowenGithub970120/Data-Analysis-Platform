# Global Cattle 数据采集管线全面审计报告（触发→入库全链路）

**日期**：2026-08-27 **工作流**：工作流 1（综合代码审查）+ 数据真实性验证 **参与成员**：Cody / Archi / Tessa / Rex / Docu **审计入口**：`http://localhost:5173/system/crawler-console` → Global Cattle 部分（"一键采集全部" + 独立数据源更新） **审计范围**：前端触发 → `router.py` → `FetchAllHandler` → `JobManager` → `service.fetch_all` → collector → adapter → 源 DB → checkpoint 双写，全链路静态代码审查 + 生产库逐源实测

---

## 📌 TL;DR

- ✅ 已修复/正面项确认：43 源清单三表一致、fetch-all 不再串行、sample\_\* 端点只读、japan_estat 已注册——但"采集成功"≠"数据有效"，以下为系统性数据真实性红线。
- 🔴 **真实假数据注入**：OECD API 失败时硬编码估算值全量覆盖生产库（2010-2024 伪装 `is_forecast=0`）；korea/mexico/paraguay/south_africa 4 个独立源空转假成功（0 行报 SUCCESS，仅 checkpoint 无数据表）。
- 🔴 **数据被静默删除/降级**：4 国月度真数据被删换成 FAOSTAT 年度（MAX(date) 2025-12 → 2024-01 倒退，8 表同一时间戳批量重写）；imf_weo 生产库 480 → 0 行清空（8/17 备份有 480 行可回灌）。
- 🔴 **加工数据冒充原始**：japan `production_kg = head_count × 400` 合成入库（实测 22874 行 ratio 恒为 400.0）；uk 存在未来日期行（2026-12-01，132 行）与零售价单位标错（303-4744 GBP/kg，疑似 ~100 倍）。
- 🔴 **可靠性新红线（Rex）**：`crawl_checkpoint` 被 UUID 垃圾行污染 **93.5%**（2683/2870 行，每次采集净增 1 行、无界增长）；全部 **35 个失败采集器 `error_message` 仍为空**（8/17 只修了一半）；破坏性写入（DELETE/DROP/REPLACE）仅 faostat 1 个适配器有写前备份。
- 严重度分布：🔴 严重 10 项 / 🟠 高 15 项 / 🟡 中 12 项 / 🟢 正面确认 9 项，整体评级 **🔴 不通过（Request Changes）**。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🔴 不通过（Request Changes） |
| 阻塞项 | 数据真实性红线 5 项 + 架构缺口 2 项 |
| 一句话结论 | **采集"成功" ≠ 数据"有效"**；存在真实假数据注入（OECD fallback）、数据被静默删除/降级（4 国月度表、imf_weo 清空）、加工数据冒充原始（japan ×400） |
| 严重度分布 | 🔴 严重 10 项 / 🟠 高 15 项 / 🟡 中 12 项 / 🟢 正面确认 9 项 |
| 已修复/正面项 | 43 源三清单一致、fetch-all 不再串行、sample\_\* 只读、幂等 ON CONFLICT、japan_estat 已注册 |
| 建议下一步 | 先止血（禁止 fallback 写库、回灌 imf_weo、核实 4 国数据去向），再建数据治理（SOURCE_CATALOG / 源→表所有权 / 数据类标注 / 新鲜度监控） |

---

## 🔍 审查发现（按严重度排序）

> 合并 Cody 两轮代码审查产出（去重）+ Archi 架构评估 + Tessa 逐源实测，全量列出。排序：🔴 → 🟠 → 🟡。🟢 正面确认清单见文末。

### 🔴 严重（8 项）——数据真实性红线 / 架构致命缺口

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴 | 数据真实性/假数据注入 | `oecd_collector.py:190-203,342-634,674` | OECD API 失败时回退到**硬编码估算值**并 `DELETE + INSERT` **全量覆盖生产库**，2010-2025 打 `is_forecast=0` 伪装为实测；实测 `oecd_meat_consumption` 现 240 行，2010-2024（150 行）`is_forecast=0`、2025-2033（90 行）`is_forecast=1`，历史段与 API 真值不可区分 | fallback 值**禁止写生产库**；如需落库必须 `is_forecast=1` + 显式来源标记（如 `source='HARDCODED_FALLBACK'`）；删除前备份 | Cody |
| 2 | 🔴 | 数据真实性/空转假成功 | `korea_krei.py:62,160` / `mexico_senasica.py:193` / `paraguay_senacsa.py:159` / `south_africa_daff.py:62,158` | `_COMTRADE_SNAPSHOT_ENABLED=False`，采集器仅 ping 首页、0 行落库却返回 `success=True`；实测 4 个独立库（`cattle_korea/mexico/paraguay/south_africa.db`）**仅 `_fetch_state` + `crawl_checkpoint`，无任何数据表** | 空结果必须 `success=False` + 明确失败原因；无数据表 = 未采集，不得报 SUCCESS | Cody+Tessa |
| 3 | 🔴 | 数据真实性/加工冒充原始 | `japan_estat.py:1152,1272` | `production_kg = head_count × 400` 合成值直接入库，未标注 derived；实测 `japan_estat_production` 22874 行 ratio 恒为 400.0（抽样 8/8） | 改存原始统计值；加工值单独列并命名 `production_kg_derived`；记录推导公式与源 | Cody |
| 4 | 🔴 | 架构/死源注册 | `collectors/__init__.py:124`；`_base_repositories.py:255-264,364-375` | `gee_ndvi` 的 import 失效仍注册、`enabled` 硬编码 `True`，导致 **fetch-all 每次必失败 1 源** | 修复 import/注册，或将其从 fetch-all 下线；`enabled` 改为配置驱动 | Cody |
| 5 | 🔴 | 数据真实性/静默删数据 | `cattle_fao.db`（生产库，非代码） | 4 国月度真数据被删并降级为 FAOSTAT 年度：8 表（korea_hanwoo/inventory、mexico_inventory/slaughter、paraguay_inventory/slaughter、south_africa_inventory/slaughter）现为 FAOSTAT 年度 1961-2024（64 行，`source='FAOSTAT'` 默认），MAX(date) 2025-12 → 2024-01 **倒退**；8 表同一时间戳 `2026-08-19 15:10:21` 批量重写；`_backups_faostat/` 中 8/17 备份仍含月度表（korea_imports 等） | 从 8/17 备份恢复月度数据表；确认降级前备份完整性；修复时遵守"删除前备份"铁律并记录 | Tessa |
| 6 | 🔴 | 数据真实性/库被清空 | `cattle_global.db::imf_weo`（生产库） | imf_weo 生产库 **480 → 0 行清空**；`_backups_fake_residual_2026-08-17/cattle_global.db` 备份含 480 行可回灌 | 从 8/17 备份回灌 480 行；排查清空触发点（DELETE 全表后无数据落库） | Tessa |
| 7 | 🔴 | 数据新鲜度/注册陷阱 | `japan_estat`（Archi 复查） | `japan_estat` 已补注册进 fetch-all，但 checkpoint 无该源记录（`crawl_checkpoint` 仅 2 条、max 2026-08-14）；`monthly:15 SKIPPED` 计成功；数据停 2024-01~2025-01 约 19 个月 | SKIPPED 不得计成功；补 checkpoint 记录；确认 e-Stat 月度数据管道是否真在跑 | Archi |
| 8 | 🔴 | 架构/可观测性 | `cattle_usa.db`（60 表 10 源共享）、`cattle_climate.db`（43 表 10 源共享） | 共享库掩盖逐源真相：`list_tables` 按库扫描并归给所有共享源，导致逐源健康度/新鲜度**不可查**（8/17 报告已注明口径限制，至今未根治） | 建立"源 → 表所有权目录"；共享库内表按源标注 owner；健康接口按源校验其实际表 | Archi |
| R1 | 🔴 | 可靠性/表膨胀 | `_base_repositories.py:397-497`；`services.py:348` | `SqlFetchTaskRepository.save()` 把 `task_id.split(':')[1]`（`uuid.hex[:12]`）当 `table_name` 写入 crawl_checkpoint，每次采集净增 1 行垃圾行。实测 2870 行中 **2683 行（93.5%）为 UUID 表名**，仅 187 个真实 (source, table)；top 污染 climate 96 / argentina 88 / brazil 81，无界增长 | `save()` 改用真实 `meta['tables']`；存量垃圾行备份后清理；fetch_task 历史与 checkpoint 分表 | Rex |
| R2 | 🔴 | 可靠性/失败可观测性 | 35 个采集器 `except Exception` 路径 | **全部 35 个返回 `success=False` 的采集器均不设置 `error_message`**（`error_message=None`），真实原因（异常类型/HTTP 状态/URL）只在 `logger.exception`，未入库；`base_collector.py:289-297` 兜底只补非空串（实测为 "fetch failed: 13 rows error, 32448 inserted, 5665 skipped" 等），语义无用 | FetchResult 增加 `http_status_code/exception_type/upstream_url` 字段；采集器统一 `_error_result(e)` 填 `f"{type(e).__name__}: {e}"`；`_write_crawl_log` 透传 | Rex |

### 🟠 高（12 项）——正确性 / 一致性问题

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 9 | 🟠 | 数据真实性/假零 | `data_cleaner.py:46-48,62-64,118-120,371-373,481-483` | 清洗层 `except ValueError: 0.0` 将解析失败静默记为 0.0 假零，与真实 0 无法区分 | 改为 `NULL` + 记录错误计数/日志；禁止吞异常为数值 0 | Cody |
| 10 | 🟠 | 数据真实性/单位错置 | `japan_estat.py:1522-1532` | Comtrade USD 值存入 `value_jpy` 列，货币单位错置 | 拆列或改列名 `value_usd`；入库前校验货币字段语义 | Cody |
| 11 | 🟠 | 并发安全 | `router.py:247-289`；`services.py:135-152` | 单源 fetch 无并发守卫；DB 锁按 service 实例隔离（多实例可同时写同一库） | 单源采集加锁 + 全局互斥（跨实例）；锁粒度到源/表 | Cody+Archi |
| 12 | 🟠 | API 契约/死字段 | `schemas.py:106` | `FetchAllRequest.sourceNames` 死字段：`handle_async` 忽略、前端恒发 `[]` | 实现 sourceNames 子集采集，或移除该字段并同步前端/OpenAPI | Cody+Archi |
| 13 | 🟠 | 指标语义 | `base_collector.py:314-331` | `rows_inserted` 双重语义累加夸大（插入+更新+跳过混合计数） | 拆分 inserted/updated/skipped 指标；对外口径统一 | Cody |
| 14 | 🟠 | 数据真实性/假日期 | `data_cleaner.py:213-219,487-503` | 清洗规则遇到未知 period 生成 `YYYY-01-01` 假日期 | 未知 period 置 NULL + 告警；禁止凭空补 1 月 1 日 | Cody |
| 15 | 🟠 | 数据治理/可追溯 | `base_collector.py:445-480`；`data_cleaner.py:651-733` | 原始/派生无目录分类；24 条写路径的清洗变换未文档化，无法审计每张表数据来源 | 建立数据血缘文档；为写路径标注 raw/normalized/proxy/derived | Archi |
| 16 | 🟠 | 前后端契约漂移 | `cattle-global-scripts.ts:828-849` vs `crawl_health_handler.py:149-156` | japan 卡片：前端读 `logs/japan`、`/sources/japan/health` 404，前后端路径不一致 | 对齐前端请求路径与后端路由；加契约测试 | Cody+Archi |
| 17 | 🟠 | 死源/API 不挂载 | `router.py:211-216`（注释） | GEE/GRACE 采集器仍在 fetch-all 但 API 不挂载（`gee_ndvi_proxy` 仍在采）；注：实测 `grace_tws` 为真实 GRACE_GSFC 数据 2032 行、非模拟 | 明确 GEE 去向（修复或下线）；GRACE 若保留则挂载 API 或标注内部使用 | Archi+Cody |
| 18 | 🟠 | 数据真实性/未来日期 | `cattle_uk.db::uk_slaughterings` | 存在未来日期行：2026-09-01 ~ 2026-12-01 共 132 行（每月 33 行），MAX(date)=2026-12-01 | 未来日期守卫：采集/清洗拒绝 date > today；定位未来行来源 | Tessa |
| 19 | 🟠 | 数据真实性/单位错误 | `cattle_uk.db::uk_retail_prices` | `price_gbp_per_kg` 实测 303~4744 GBP/kg（如 Beef fillet steak 4744），疑似 ~100 倍单位错（真实约 £40-50/kg） | 校准单位换算（g↔kg / 每头↔每公斤）；加量级校验告警 | Tessa |
| 20 | 🟠 | 数据新鲜度/停滞 | `cattle_mla.db` 多表 | mla 多表停 2025-12：`mla_report10_nlrs_slaughter` MAX 2025-12-26、`mla_report3_slaughter_prod` 2025-12-01、`mla_report5_indicators_by_indicator` 2025-12-29；8/17 曾误报"已最新" | 复核 mla 上游发布节奏；停滞超阈值告警而非报成功 | Tessa |
| R4 | 🟠 | 可靠性/备份缺失 | 破坏性写各适配器 | 写前备份仅 `faostat_adapter.py:274-290`（`conn.backup()` 在线备份）实现；其余 DELETE/DROP/REPLACE 全部无备份保护：`agridata_adapter.py:247`、`comtrade_adapter.py:619`、`ers_feed_grains_adapter.py:107`、`nass_cold_storage_adapter.py:88`、`wasde_collector.py:198-220`（RENAME+DROP 用完即删）等 17+ 处——违反"删除/覆盖前必须备份"铁律 | 推广 faostat `backup_db()` 为"备份守卫"装饰器；破坏性写前强制备份并校验成功 | Rex |
| R5 | 🟠 | 可靠性/事务边界 | `base_collector.py:455-560` | 清洗+checkpoint 同事务原子提交，但 adapter 对源表的 DELETE+INSERT 发生在**另一连接、更早阶段**（事务外）；中途失败源表可能停在"已删未插/半覆盖"态，事务回滚救不了源表 | adapter 写入纳入同一事务，或写前备份 + 失败自动恢复 | Rex |
| R6 | 🟠 | 可靠性/结构化错误缺失 | `db/models/crawl_log.py:54-58`；`services.py:154-200` | crawl_log 有 `http_status_code`/`trace_id` 列，但 `_write_crawl_log` 从不传；实测 263 条 crawl_log 全部 `http_status_code=NULL`；FetchResult/FetchTask 无对应字段 | FetchResult 加字段 + 透传；crawl_log 增加 `exception_type`/`upstream_url` 列 | Rex |

### 🟡 中（10 项）——健壮性 / 一致性问题

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 21 | 🟡 | 安全/健壮性 | `uruguay_adapter.py:409-427,450-458` 等 | 动态建表/插入列名未净化（拼接表名/列名） | 列名白名单校验 + 参数化/引用标识符 | Cody |
| 22 | 🟡 | 前端功能缺陷 | `CattleGlobalPanel.vue:404,476-522` | DDD 气候聚合卡只触发 climate 单源；`CLIMATE_SOURCES` 缺 `pasture_*` | 补全气候相关源到聚合触发清单 | Cody |
| 23 | 🟡 | 数据完整性 | `japan_estat.py:1106-1113` | 跳过 0 值行，导致时间序列断点（缺 0 值记录） | 保留 0 值行或记录跳过日志 | Cody |
| 24 | 🟡 | 安全/密钥 | `japan_estat.py:41` | e-Stat `appId` 硬编码于源码 | 移至环境变量/密钥管理；轮换已泄露密钥 | Cody |
| 25 | 🟡 | 数据完整性 | `uruguay_adapter.py:1345-1359` | `_merge_faena_p1_rows` 用 `or 0` 补齐缺失值，掩盖真实缺失 | 缺失置 NULL + 记录；禁止隐式 0 补齐 | Cody |
| 26 | 🟡 | 健壮性 | `uruguay_adapter.py:1009-1012` | `FAENA_P4` 列位硬编码，源站改版即错位 | 列位按表头动态映射 + 列位漂移检测 | Cody |
| 27 | 🟡 | 前端行为缺陷 | `CattleGlobalCard.vue:314` | 硬编码 `fullRefresh=true` 绕过 SKIPPED 窗口，每次强制全量刷新 | 尊重后端 SKIPPED 逻辑；仅用户显式要求时 fullRefresh | Cody |
| 28 | 🟡 | 数据治理/批量重写 | 生产库（oecd/faostat 等 8 表） | 批量同戳整表重写（`DELETE+INSERT`），无审计与备份痕迹（oecd 2026-08-02 同戳、FAO 8 表 2026-08-19 同戳） | 批量重写前强制备份 + 写入审计日志（old/new 行数） | Tessa |
| 29 | 🟡 | 数据正确性/年份偏移 | `cattle_uruguay.db::inac_exportacion_destino` | 年份 -1 偏移（源文件 2026_06 与 year/mes 错位；现 year 范围 2011-2026） | 以 source_file 为锚重放解析，核对 year/mes 映射 | Tessa |
| 30 | 🟡 | 元数据错位 | 各库 `_fetch_state`（如 `cattle_korea.db`） | `_fetch_state` 元数据列错位：`last_date` 存源名（korea_krei/mexico_senasica 等）、`_fetch_state` 计数列错位（如 `cattle_global.db` last_date=480 实为行数） | 重写 `_fetch_state` schema 并迁移；加列语义校验 | Tessa |
| R8 | 🟡 | 可靠性/日志吞异常 | `services.py:199-200` | `_write_crawl_log` catch 所有异常仅降级 warning，日志库故障时失败记录彻底丢失 | 写入失败重试 + 降级本地文件缓冲 | Rex |
| R10 | 🟡 | 可靠性/部署门禁 | `cattle-global-deploy-checklist.md` | 部署清单无显式 Go/No-Go 门禁，是连续勾选清单；需补 5 项阻断（备份存在非空、integrity_check 全 ok、无 running job、无未备份破坏性变更、新鲜度基线已记录） | 加门禁卡 + 回滚触发条件数值化 | Rex |

### 🟢 正面确认（8 项）——已修复 / 加固项

| # | 严重度 | 类别 | 确认内容 | 来源 |
| --- | --- | --- | --- | --- |
| 31 | 🟢 | 安全 | `sample_*` 端点只读，不写库（采样/健康路径与写路径隔离） | Cody |
| 32 | 🟢 | 安全 | 查询层 SQL 注入防护良好（参数化查询） | Cody |
| 33 | 🟢 | 一致性 | checkpoint 双写 + 清洗/checkpoint 同事务（原子性） | Cody |
| 34 | 🟢 | 一致性 | 三清单 43=43=43 同步一致（`_SOURCE_META` / job status / `/sources`） | Cody |
| 35 | 🟢 | 性能 | fetch-all 不再串行：semaphore 按 DB 锁修复并发（8/17 串行缺陷已闭环） | Cody+Archi |
| 36 | 🟢 | 一致性 | 幂等 ON CONFLICT 规范（重跑不产生重复行） | Cody |
| 37 | 🟢 | 注册 | japan_estat 已注册进 fetch-all 清单（8/17 缺口已补） | Cody+Archi |
| 38 | 🟢 | 数据真实性 | 实测 `grace_tws` 为真实 GRACE_GSFC 数据 2032 行，非模拟/非合成 | Tessa |
| 39 | 🟢 | 可靠性 | JobManager 重启将 running job 标 `interrupted`（`job_manager.py:143-149`），无僵尸 job 残留 | Rex |

---

## 🏗️ 架构影响评估（Archi 章节）

### 端到端数据流（触发 → 入库全链路）

```
前端 crawler-console（Global Cattle 卡片）
  │  "一键采集全部" / 独立数据源更新
  ▼
router.py（POST /api/v1/cattle-global/fetch-all、/fetch/{source}）
  ▼
FetchAllHandler ── 校验 / 过滤 ── JobManager（异步 job 跟踪）
  ▼
service.fetch_all ── 按源分派
  ▼
collector（per source）── enabled 注册表 / _SOURCE_META 清单
  ▼
adapter（解析器：_num / _merge_* / _p_* 面板解析）
  ▼
data_cleaner（清洗：类型转换、period 归一、0/默认值处理）
  ▼
源 DB（SQLite，按源/共享库落盘）
  ▼
checkpoint 双写（crawl_checkpoint + _fetch_state，同事务）
```

### 原始进入点与加工点

| 阶段 | 角色 | 关键风险 |
| --- | --- | --- |
| **原始进入点** | collector 拉取源数据 | API 失败 → fallback 注入（OECD 🔴）；0 行伪装成功（4 源 🔴） |
| **加工点 1** | adapter 解析/换算 | 列位硬编码错位（FAENA_P4 🟡）；货币列错置（value_jpy 🟠）；年份偏移（destino 🟡） |
| **加工点 2** | data_cleaner 清洗 | 假零 0.0（🟠）；假日期 YYYY-01-01（🟠）；24 条变换未文档化（🟠） |
| **加工点 3** | 合成/推算 | japan ×400 合成冒充原始（🔴）；FAOSTAT 年度降级（🔴） |
| **入库** | 写源 DB + checkpoint | 批量 DELETE+INSERT 同戳重写（🟡）；库被清空（imf_weo 🔴） |

### ADR 建议（Architecture Decision Records）

| ADR | 主题 | 要解决的问题 |
| --- | --- | --- |
| 001 | **单一 SOURCE_CATALOG** | 消除 6 处人工同步清单（COLLECTOR_REGISTRY / \_SOURCE_META / job / /sources / 前端 / checkpoint），单一权威来源 |
| 002 | **源 → 表所有权目录** | 共享库（cattle_usa 60 表 / cattle_climate 43 表）逐源健康/新鲜度不可查；每表标注 owner source |
| 003 | **原始/派生数据政策** | 定义 raw / normalized / proxy / derived 分类；derived 值必须显式标注、不得冒充原始；删除前强制备份 |
| 004 | **采集并发与作业隔离** | 单源锁 + 全局互斥（跨实例）；锁粒度到源/表；fetch-all 与单源 fetch 互斥 |
| 005 | **API 契约对齐** | FetchAllRequest.sourceNames 死字段、japan 卡路径漂移、GEE/GRACE 挂载口径；契约测试落地 |

---

## 🧪 数据真实性复测（Tessa）

### 逐源证据表（生产库实测，2026-08-27 扫描）

> 扫描脚本：`_qa_cg/tessa_freshness.py` → 原始输出 `_qa_cg/tessa_freshness_raw.json`（20 个 DB 全表）；本节为该数据的抽查/复核汇总。

| 源 | DB | 核心表 | MAX(date) | rows | verdict |
| --- | --- | --- | --- | --- | --- |
| global（imf_weo） | cattle_global.db | imf_weo | （空表） | **0** | 🔴 被清空（8/17 备份 480 行） |
| global（oecd） | cattle_global.db | oecd_meat_consumption | 2033(year) | 240 | 🔴/🟠 含未来年 2033；2010-2024 is_forecast=0 与 API 真值不可区分 |
| argentina | cattle_argentina.db | mag_analitico_precios | 2026-08-21 | 230949 | ✅ 正常高频 |
| australia | cattle_australia.db | aus_slaughter_v2 | 2026-Q1 | 35027 | ⚪ 季度正常 |
| brazil | cattle_brazil.db | b3_bgi_futures | 2026-08-24 | 11965 | ✅ 正常 |
| canada | cattle_canada.db | canada_federal_slaughter_monthly | 2026（week_count=5 疑错位） | 2136 | 🟡 列解析需确认 |
| europe | cattle_europe.db | agridata_beef_prices | 2026-08-24 | 133808 | ✅ 正常 |
| usa | cattle_usa.db | ams_lmr_cattle_prices | 2026-08-25 | 81271 | ✅ 正常（60 表共享） |
| usa | cattle_usa.db | ams_lmr_boxed_beef | 2026-08-22 | 2858 | ✅ 已修复（8/17 曾停 2025-12） |
| usa | cattle_usa.db | fas_gats_beef_trade | 2025 | 5348 | ⚪ 年度正常 |
| mla | cattle_mla.db | mla_report10_nlrs_slaughter | 2025-12-26 | 7814 | 🔴 停 2025-12 |
| mla | cattle_mla.db | mla_report3_slaughter_prod | 2025-12-01 | 5730 | 🔴 停 2025-12 |
| mla | cattle_mla.db | mla_report5_indicators_by_indicator | 2025-12-29 | 71375 | 🔴 停 2025-12 |
| new_zealand | cattle_new_zealand.db | nz_livestock | (As at June 30 2025) | 19626 | ⚪ 年度正常 |
| uruguay | cattle_uruguay.db | inac_faena_bovinos_mensual | 2026 | 192 | ✅ 正常 |
| uruguay | cattle_uruguay.db | inac_exportacion_destino | 2026 | 6603 | 🟡 年份 -1 偏移待核 |
| comtrade | cattle_comtrade.db | comtrade_trade | 2025 | 5365 | ⚪ 年度正常 |
| fao | cattle_fao.db | fao_prices | 2025 | 75509 | ✅ 正常 |
| fao（korea） | cattle_fao.db | korea_hanwoo / korea_inventory | 2024-01-01 | 64×2 | 🔴 月度真数据被删→FAOSTAT 年度（同戳批量重写） |
| fao（mexico） | cattle_fao.db | mexico_inventory / mexico_slaughter | 2024-01-01 | 64×2 | 🔴 同上 |
| fao（paraguay） | cattle_fao.db | paraguay_inventory / paraguay_slaughter | 2024-01-01 | 64×2 | 🔴 同上 |
| fao（south_africa） | cattle_fao.db | south_africa_inventory / south_africa_slaughter | 2024-01-01 | 64×2 | 🔴 同上 |
| korea | cattle_korea.db | （无数据表） | — | 0 | 🔴 仅 checkpoint，空转假成功 |
| mexico | cattle_mexico.db | （无数据表） | — | 0 | 🔴 仅 checkpoint，空转假成功 |
| paraguay | cattle_paraguay.db | （无数据表） | — | 0 | 🔴 仅 checkpoint，空转假成功 |
| south_africa | cattle_south_africa.db | （无数据表） | — | 0 | 🔴 仅 checkpoint，空转假成功 |
| japan | cattle_japan.db | japan_estat_production | 2026-08-01(inserted_at) | 22874 | 🔴 合成（ratio=400），数据停 2024-01~2025-01 |
| japan | cattle_japan.db | japan_estat_slaughter | 2026-08-01(inserted_at) | 22874 | 🔴 合成（ratio=400） |
| japan | cattle_japan.db | japan_estat_trade | 2026-08-25 | 204 | 🟠 已更新但 USD 存 value_jpy 列 |
| uk | cattle_uk.db | uk_slaughterings | 2026-12-01 | 15838 | 🔴 未来日期 132 行 |
| uk | cattle_uk.db | uk_retail_prices | 2026-07-13 | 2658 | 🟠 单位标错（303-4744 GBP/kg） |
| climate | cattle_climate.db | grace_tws | 2026-03-01 | 2032 | ✅ 真实 GRACE 数据（非模拟） |
| climate | cattle_climate.db | grain_futures | 2026-08-24 | 18378 | ✅ 正常（43 表共享） |
| global_psd | data/app/global_psd.db | psd_raw | 2026-08-14 | 3927 | ✅ 正常 |
| backend 占位 | backend/data/_.db、database/data/_.db | （无表） | — | 0 | ⚠️ 0 字节/空占位待清理 |

### 假数据异常清单（Tessa 实测确认）

1. 🔴 **imf_weo 清空**：生产 480 → 0 行；8/17 备份 `_backups_fake_residual_2026-08-17/cattle_global.db` 含 480 行可回灌。
2. 🔴 **4 国月度真数据降级删除**：8 表从月度（2025-12-01）被替换为 FAOSTAT 年度（1961-2024，64 行，`source='FAOSTAT'`），同时间戳 `2026-08-19 15:10:21` 批量重写；`_backups_faostat/cattle_korea_20260817_141931.db` 等备份仍含月度表（korea_imports / mexico_exports / paraguay_exports / south_africa_exports）。
3. 🔴 **japan 表合成**：`japan_estat_production/slaughter` 22874 行 `production_kg = head_count × 400`（ratio 恒 400.0），无 derived 标注。
4. 🔴 **uk 未来日期**：`uk_slaughterings` 2026-09-01 ~ 2026-12-01 共 132 行未来日期。
5. 🟠 **uk 单位**：`uk_retail_prices.price_gbp_per_kg` 303~4744 GBP/kg，疑似 ~100 倍（Beef fillet steak 4744）。
6. 🟡 **批量同戳整表重写**：oecd（2026-08-02 同戳 240 行）、FAO 8 表（2026-08-19 同戳）均无备份/审计痕迹。
7. 🟡 **年份偏移**：`inac_exportacion_destino` 源文件 2026_06 与 year/mes 错位。
8. 🟡 **\_fetch_state 元数据列错位**：`last_date` 列存源名/行数（korea_krei、480 等）。
9. ✅ **未发现 sample 表写入生产库**（sample\_\* 端点只读确认）。

### 测试计划（建议）

**pytest 回归套件（新增）**

| 测试              | 断言                                                              |
| ----------------- | ----------------------------------------------------------------- |
| 表存在性          | 每个注册源对应 DB 中必须存在其声明的数据表（非仅 checkpoint）     |
| 新鲜度 + 倒退检测 | 核心表 `MAX(date)` ≥ 阈值；且**不得低于上次记录值**（倒退即失败） |
| 未来日期守卫      | 任何数据表不得出现 `date > today` 的行                            |
| 量级/单位校验     | 价格/产量列在合理区间（如 GBP/kg < 200；ratio 恒定值告警）        |
| 批量写入告警      | 单源单次 `DELETE+INSERT` 行数波动超阈值 → 告警/阻断               |
| 无 mock 表        | 生产库不得出现 sample/mock/测试表                                 |

**定时监控（cron）**

- 每日：新鲜度扫描（MAX(date) per 核心表）+ 未来日期守卫 + 空表检测。
- 每周：倒退检测（对比上周基线）+ 批量重写审计（同戳全表重写检测）+ 单位/量级异常报告。

---

## ⚙️ 可靠性/可运维性评估（Rex 章节）

> 实测直连 `data/` 下 SQLite 验证（非仅代码推演）。可靠性发现 R1-R10 已并入上方审查发现表（R 编号），本节补充 SLO、回滚矩阵与部署清单评审。

### 新鲜度 SLO 阈值（stale = today − MAX(date)，按 `_update_frequency` 分级）

| 频率 | 示例源 | WARN(SEV3) | CRIT(SEV2) | 说明 |
| --- | --- | --- | --- | --- |
| daily | ams_lmr / pasture_weather / climate 多数 | ≥4 天 | ≥10 天 | 预期每天更新 |
| weekly | nass_pasture_condition(weekly:MON) | ≥10 天 | ≥18 天 | 错过 1 期 WARN、2 期 CRIT |
| monthly:15 | korea/mexico/paraguay/south_africa/japan_estat/fas_gats | ≥45 天 | ≥75 天 | 容忍发布延迟 |
| 16days | gee_ndvi | ≥20 天 | ≥35 天 |  |
| semiannual | imf_weo(4,10) | ≥200 天 | ≥215 天 | 4/10 月 15 日 |
| annual | 年度源 | ≥380 天 | ≥400 天 |  |
| **专属硬阈值** | korea/mexico/paraguay/south_africa | — | **≥180 天即 CRIT** | 当前已 19 个月，直接进 CRIT |

### 四类守卫（全部纳入同一扫描器）

1. **倒退检测**：新 MAX(date) < 上次扫描值 → CRIT（数据回退/表被删/回滚）
2. **未来日期守卫**：MAX(date) > today+7 天 → CRIT（现 oecd 2033 / wasde 2026-12 / uk_slaughterings 2026-12 会立即触发）
3. **空表检测**：row_count=0 且表应非空 → CRIT（现 imf_weo=0 会触发）
4. **表缺失检测**：checkpoint 有记录但源表不存在 → CRIT（现 4 国正是此态）

**运行位置**：`backend/src/apps/crawler/cattle_global/scripts/freshness_scan.py`（只读扫描全部 DB_PATHS，输出 JSON + 按阈值分级），挂 cron 每日 06:00（或 Automation 每日调度）；结果注入 `GET /api/v1/cattle-global/sources/health` 每源增加 `max_date`/`staleness_days`/`freshness_status`。**不要依赖采集时 STALENESS logger**（base_collector.py:506-553）——它覆盖不到"被跳过/从未触发"的源（5 国停滞 19 个月正是从未有效触发）。

### 回滚/备份能力矩阵（Rex 实测）

| 场景 | 能否恢复 | 依据 |
| --- | --- | --- | --- | --- |
| **imf_weo 清空**（当前 0 行） | ✅ 可恢复 | `_backups_fake_residual_2026-08-17/cattle_global.db` 含 imf_weo 480 行；IMF API 可半年度重采 |
| **4 国月度表删除** | ✅ 可恢复（有损） | `_backups_trade_cleanup_2026-08-17/` 含完整数据表（korea_hanwoo=64、korea_imports=105、mexico_exports=103 等）；注意 checkpoint 记 korea_hanwoo=96 行 > 备份 64 行，恢复后落后于删除前最新值；上游仅至 2024-01，重采无法补齐 |
| **OECD DELETE+INSERT 覆盖** | ⚠️ 视备份时点 | 当前备份有 oecd 240 行可恢复；但代码无自动写前备份（R4），覆盖发生在无备份窗口则不可恢复；且备份中已是 2033 未来年（脏数据照旧） |
| **生产环境无默认备份策略** | ❌ 高风险 | runbook 引用的 `data/backups/cattle_global/daily | weekly | post-fetch` 目录**实测不存在**——`cattle-global-db-recovery.md` 的"从备份恢复"章节目前是空转的 |

**Runbook 现状**：4 个 runbook（db-recovery / deploy-checklist / collector-failure / ws-troubleshooting）均存在，db-recovery 步骤专业有效，但备份目录缺失使恢复能力形同虚设。

### 部署清单评审（cattle-global-deploy-checklist.md）— 5 条必补

1. **Go/No-Go 门禁卡**：部署前必须显式通过 5 项阻断（备份目录存在且非空 / `integrity_check` 全 ok / 无 running job / 无未备份的破坏性 schema·数据变更 / 新鲜度基线已记录），任一不满足即中止
2. **新鲜度基线 + 门禁**：部署前记录每源 MAX(date)，部署后 diff——任一核心源倒退/停滞超阈值即 No-Go 或触发回滚（现清单只比行数，发现不了 imf_weo 被清空这类事件）
3. **备份验证硬校验**：VACUUM INTO 后需 `ls` 确认非空 + `PRAGMA integrity_check` + 记录文件大小，缺一 fail-fast
4. **破坏性写入扫描闸**：grep 本次 diff 中 DELETE/DROP/TRUNCATE/REPLACE 类改动，确认对应表有备份或明确重采路径（呼应铁律）
5. **回滚触发条件数值化**：成功率 <80% / MAX(date) 倒退 / 行数降幅 >20% / `/db/health` 非 200；冒烟测试（§2.4）须验证 crawl_log 写入 success 且 error_message 为空、源表行数 >0

### 交叉确认（与 Tessa/Archi 对齐）

- Tessa 新鲜度结论独立复核**成立**；补充：4 国**数据表已物理删除**（非仅停滞），checkpoint 仍有 `last_key=2025-12-01` 记录 → 属"删除"而非"停更"，SLO 按"表缺失守卫"处理
- 未来日期守卫会立即命中 oecd(2033)/wasde(2026-12)/uk_slaughterings(2026-12)，建议作为修复清单首批

---

## 🔬 根因分析（用户关注"为什么"）

### ① 成功语义错位（假成功机制）

系统把"采集流程跑完"定义为"成功"，导致多种"假成功"形态：0 行报 SUCCESS（4 源空转）、表缺失也 success（无表存在性断言）、SKIPPED 计成功（japan_estat monthly:15）、STALENESS 仅写日志不告警。**根因**：成功判定的输入是"函数未抛异常"，而非"数据确实落库且前进"。

### ② 修复 = 删数据 / 降级掩盖真相

面对停滞源，采取的"修复"是删掉旧数据/换成低分辨率替代：4 国月度表删除并降级为 FAOSTAT 年度、imf_weo 清空。**根因**：缺乏"删除前备份"铁律的执行与审计；降级/清理被当作"修复"而不留痕，违背数据可追溯原则。

### ③ 容错方向反了

多处 fallback 是"宁可假数据不报失败"：OECD 硬编码估算值全量覆盖、清洗 `except ValueError: 0.0`、japan ×400 合成。**根因**：容错目标错位——期望是"失败要显式、可观测、可恢复"，实际写成"失败也要出数"。

### ④ 无单一真相源 + 无数据治理政策

源清单在 6 处人工同步（COLLECTOR_REGISTRY / \_SOURCE_META / job / /sources / 前端 / checkpoint），无 raw/normalized/proxy/derived 数据分类，无源→表所有权。**根因**：演进过程中未建立数据目录（Data Catalog）与治理策略，一切靠人肉核对。

### ⑤ 可观测性与测试缺位

无新鲜度告警、无倒退检测、无未来日期守卫、无空表检测——8/17 审计依赖人工扫描才发现"已最新"是假象；测试仅覆盖"采集流程可跑"，不覆盖"数据是否正确/是否在前进"。**根因**：质量门禁停留在"代码级"，未下沉到"数据级"。

---

## ✅ 行动清单（按 P0 → P1 → P2 排序）

| # | 优先级 | 行动 | 负责角色 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | P0 | **OECD fallback 禁止写库**：fallback 值改 `is_forecast=1` + 来源标记（`source='HARDCODED_FALLBACK'`），或完全不写生产库；删除前备份 | 开发 | 立即 |
| 2 | P0 | **恢复 imf_weo**：从 `_backups_fake_residual_2026-08-17/cattle_global.db` 回灌 480 行；排查清空触发点 | 开发 | 立即 |
| 3 | P0 | **核实 4 国月度数据去向**：从 `_backups_faostat/cattle_{korea,mexico,paraguay,south_africa}_20260817_*.db` 恢复月度表；同时核实 uk 未来日期 132 行与零售价单位（~100 倍） | 开发 | 立即 |
| 4 | P0 | **修复 gee_ndvi 死源或下线**：修 import/注册，或从 fetch-all 移除（结束"每次必失败 1 源"） | 开发 | 立即 |
| 5 | P0 | **japan 加工值改存原始 + 标注 derived**：`production_kg` 改存原始统计值，推算值另列 `production_kg_derived` 并记录公式 | 开发 | 立即 |
| 6 | P1 | **实现 sourceNames 子集采集或移除死字段**：`schemas.py:106` 与前端 `[]` 对齐 | 开发 | 本周 |
| 7 | P1 | **单源采集加锁 + 全局互斥**：跨实例锁、锁粒度到源/表，堵住并发写同一库 | 开发 | 本周 |
| 8 | P1 | **清洗 0.0 改 NULL + error 计数**：`data_cleaner.py` 各 `except ValueError: 0.0` 改为 NULL + 错误日志 | 开发 | 本周 |
| 9 | P1 | **新鲜度监控落地**：每日 cron 扫描 MAX(date)、阈值 + 倒退 + 未来日期 + 空表四类告警 | 开发/SRE | 下周 |
| 10 | P2 | **单一 SOURCE_CATALOG**：合并 6 处清单为单一权威来源（ADR-001） | 架构 | 下个迭代 |
| 11 | P2 | **源 → 表所有权目录**：共享库逐表标注 owner（ADR-002） | 架构 | 下个迭代 |
| 12 | P2 | **数据类标注**：raw / normalized / proxy / derived 分类落地（ADR-003），写路径变换文档化 | 架构/开发 | 下个迭代 |
| 13 | P0 | **清理 crawl_checkpoint 垃圾行 + 修 `save()`**：`SqlFetchTaskRepository.save()` 改用真实 `meta['tables']`（不再用 `task_id.split(':')[1]`）；存量 2683 行 UUID 记录备份后清理 | 开发 | 立即 |
| 14 | P0 | **失败详情结构化**：FetchResult 加 `http_status_code/exception_type/upstream_url`；35 个采集器统一 `_error_result(e)` 填 `f"{type(e).__name__}: {e}"`；`_write_crawl_log` 透传 http_status_code/trace_id | 开发 | 本周 |
| 15 | P1 | **备份守卫 + Go/No-Go 门禁**：推广 faostat `backup_db()` 为写前备份守卫（17+ 处破坏性写）；落地每日备份 + 部署门禁 5 项 + 回滚条件数值化 | SRE/开发 | 下周 |

---

## ⚠️ 待完善 / 已知局限

- **Rex 已并入**：可靠性发现 R1-R13、新鲜度 SLO、回滚矩阵、部署清单评审均已并入本报告（见 ⚙️ 章节）。
- **未验证项**：`oecd_meat_consumption` 是否已被 fallback 污染（现 240 行含 2033 未来年，历史段 is_forecast=0 无法与 API 真值区分）；6 国表现存行（korea_hanwoo 等）的真实来源与上游停发原因；uruguay 解析重放回归（destino 年份 -1 偏移的完整复现）；japan `production_kg` 是否已被前端消费（若已展示则影响升级）。
- **占位库待清理**：`backend/data/*.db`、`database/data/*.db` 存在 0 字节/空占位 .db，需清理并纳入 .gitignore 规范。
- **后端未确认在线**：本次以**静态代码 + 生产 DB 实测**为准（未做 live API 重放）；`http://localhost:5173` 入口未验证在线状态。
- 本报告严重度分布（🔴 10 / 🟠 15 / 🟡 12 / 🟢 9）为合并去重后统计，与 8/17（6 失败 + 停滞）及 8/26（乌拉圭 exportador 闭环）口径不同，不重复计数。

---

## 📚 数据来源 & 成员产出索引

| 来源 | 说明 | 路径/位置 |
| --- | --- | --- |
| Cody | 代码审查产出（两轮，已去重合并） | 审查发现表（🔴/🟠/🟡 多数条目） |
| Archi | 架构评估（数据流、原始/加工点、ADR 建议） | 架构影响评估章节 |
| Tessa | 逐源实测（20 DB 全表扫描） | `_qa_cg/tessa_freshness_raw.json`、`_qa_cg/tessa_*.py` 取证脚本 |
| Rex | SRE 可靠性评估（checkpoint 污染、error_message 全空、备份矩阵、新鲜度 SLO、部署门禁） | 审查发现表 R 系列条目 + ⚙️ 章节 |
| 8/17 半审计报告 | 数据源更新跟踪（43 源逐源核对 + 停滞清单） | `deliverables/engineering-assurance/data-update-global-cattle-2026-08-17.md` |
| 8/26 闭环报告 | 数据管线修复全链路闭环（uruguay exportador ×1000 验证等） | `deliverables/engineering-assurance/closure-crawler-all-fixes-2026-08-26.md` |
| 备份证据（本次复核） | imf_weo 480 行备份、FAO 8 表月度备份、japan ratio=400、uk 未来日期/单位、OECD is_forecast 分布 | `data/cattle_global/_backups_fake_residual_2026-08-17/`、`_backups_faostat/`、各生产 DB 直查 |
| 审计入口 | crawler-console → Global Cattle | `http://localhost:5173/system/crawler-console` |

---

> **免责声明**：本报告由工程保障团队 AI 协作生成（Cody / Archi / Tessa / Rex / Docu），基于静态代码审查与生产数据库实测；所有关键数据真实性结论均已附 DB 级证据，但 fallback 污染、上游源站行为等外部因素仍存在未验证空间。报告中的修复建议需由人类工程负责人复核后执行；任何涉及生产数据删除/回灌的操作必须遵循"先备份、可回滚、留审计"原则。
