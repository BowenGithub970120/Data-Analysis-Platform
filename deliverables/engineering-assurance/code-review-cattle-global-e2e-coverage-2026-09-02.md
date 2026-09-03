# Global Cattle 端到端检查报告：后端数据 → API → 前端作图覆盖审计

**日期**：2026-09-02 **工作流**：工作流 1（全面代码审查）扩展 · 端到端链路审计 **参与成员**：Cody（代码审查师）/ Archi（系统架构师）/ Tessa（测试专家）/ Rex（SRE 工程师）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：cattle_global 端到端链路（采集→入库→API→前端 16 Tab 图表）整体成立、无 mock、数据 98% 为真实采集（19 库 370 表 635 万行），freshness crit=0；但存在显著的「采了不用 + 测了不深」失衡——约 **30+ 张表有真实数据却未在前端作图**，其中 Canada 全源 ~70 万行是最重灾区；另有 1 个注册后 100% 失败的死端点、5 张前端死引用表、2 个"数据已拉但组件是死代码"的可视化缺口。
- 严重度分布（初判）：🔴严重 2 项 / 🟠高 6 项 / 🟡中 5 项 / 🟢低 4 项
- 阻塞 / 非阻塞：**非阻塞**（无 CRIT 数据问题、无安全漏洞、无 SEV1），但有 P0 行动项需决策
- ⚠️ **复核修正（下午组件树 + 全库实测）**：初判高估了 6 项严重度——climate 指数簇 / `FaoSection` / `WasdeSection` / `MacroSection` 实为**已挂载作图**（非死代码）；`trade_router` 死端点与 4 国滞留表**当前已不存在**；`SouthAfricaCollector` `__all__` **已清理**。修正后分布 **🔴0 / 🟠4 / 🟡5 / 🟢5，无 P0 硬阻塞**。详见文末《续：待完善项核查》。

---

## 🎯 核心结论卡片

| 项目         | 内容                                                                   |
| ------------ | ---------------------------------------------------------------------- |
| 整体评级     | 🟡 有条件通过                                                          |
| 阻塞项数量   | 0（无 SEV1 / 无 CRIT / 无安全漏洞）                                    |
| 关键行动项   | 6 条（P0×2 / P1×3 / P2×1）                                             |
| 后端数据规模 | 19 库 / 370 表 / 6,355,963 行 / 44 采集器 / 42 源                      |
| 前端覆盖     | 16 Tab（13 国全链 + 气候 + 牧区 + 全球供需 + 海运），真实 API、无 mock |
| 建议下一步   | ① 决策 Canada 数据去向；② 清死代码；③ 复活 FAO 供需 / WASDE 多品种作图 |

---

## 🔍 核心发现：后端有数据但前端未作图（交叉比对清单）

> 判定标准：库中有真实数据 + 前端图表/聚合器/extractor 无消费 + 无被前端调用的专用 API。来源列 = 成员（Cody=后端矩阵 / Archi=前端矩阵 / Tessa=数据实测 / Rex=监控实证）。🔴=严重 🟠=高 🟡=中 🟢=低。

| # | 严重度 | 数据域 | 表（行数 / 最新日期） | 问题描述 | 建议 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | **Canada 全源 ~20 表 ~70 万行** | farm_prices(354,207)、cattle_inventory(154,662)、livestock_value_head(40,047)、cattle_slaughter_pid(32,703)、cattle_supply_disp(24,486)、red_meat_supply(17,796)、frozen_meat_stocks(15,600)、dairy_stats(16,302)、cattle_supply_balance(10,296)、cattle_live_imports(12,123) 等 | 采集投入最大的源，前端仅消费 6/32 张（canada_federal_slaughter_monthly、statcan_cattle_inventory 等），**无专用 API**，且是测试空白区（无数据完整性用例）——双重风险 | 决策二选一：补专用 API+图表，或降级采集频率省资源 | Tessa+Cody |
| 2 | 🔴严重 | **trade_router 死端点 + 4 国存量贸易表滞留** | `/trade/data`（DB_PATHS/TABLE_NAMES 置空）；korea_imports(105)、mexico_exports(69)、paraguay_exports(451)、korea_hanwoo(96) 滞留库内 | trade_router 注册了 100% 失败的 API（任何调用返 400），前端 src 无引用；4 国贸易快照表已治理停用但数据未清理，korea_hanwoo 与治理文档"已删除"声明不符 | 移除 trade_router 死端点（或重接 comtrade_trade）；清理 4 国滞留表；删 korea_hanwoo | Cody+Rex+Tessa |
| 3 | 🟠高 | **Europe agridata 非牛肉 4 表** | agridata_cereal_prices(186,380)、agridata_dairy_prices(69,730)、agridata_pigmeat_prices(24,745)、agridata_sheep_prices(18,547) | 仅 beef/raw_milk 被消费；cereal/dairy/pigmeat/sheep 有真实数据、无前端图表（dairy 有 /agridata/dairy-prices 端点但前端未接图） | 按需补图或登记为"采集即储备"，明确不展示 | Tessa+Cody |
| 4 | 🟠高 | **climate 指数簇 ~20 表** | romi_daily(12,996)、wb_pink_sheet(4,710)、ao_aao、atl_sst、ea_wr、nino_sst、nino34_bom、nino_weekly、olr、pac_warmpool、tna_tsa、tni、whwp、pdo、qbo、mei、amo、nao、teleconn 等 | 多数仅在 climate-base 信号解释 meta 中引用，无独立图表卡片；其中 8 张（nino_sst、pdo、mei、mjo_rmm 等）同时无 freshness 监控 | 确认哪些需独立作图；其余在信号 meta 中显式标注"仅供信号参考"，补监控 | Tessa+Rex+Archi |
| 5 | 🟠高 | **FAO 供需平衡（数据已拉、组件死代码）** | /fao/supply-demand（fao_prices 75,509 行） | 聚合器已拉取 faoSupplyDemand，但 `FaoSection.vue` 未挂入任何 dashboard——**数据拉了没人渲染** | 复活 FaoSection 挂入全球供需 Tab，或移除拉取逻辑 | Archi+Cody |
| 6 | 🟠高 | **WASDE 多品种（仅玉米作图）** | /wasde/commodities（wasde_data 30,888 行） | 后端支持大豆/小麦/玉米等多品种，前端仅美国 S1 用 CornWasdeSection 消费玉米；全局 `WasdeSection.vue` 是死代码 | 复活全局 WasdeSection 或明确只展示玉米 | Archi |
| 7 | 🟠高 | **mars_daily_summary / mars_direct_slaughter 孤儿表 + 端点误导** | 有表有数据，无任何 API 读 | `/mars/daily-summary`、`/mars/direct-slaughter` 端点名=表名，但**实际读 ams_lmr_cattle_prices**；前端 DirectSlaughterSection/DailySummarySection 画的是 AMS 数据，mars\_\* 两张表成为孤儿 | 改读真表，或重命名端点消除误导，或删除孤儿表 | Cody+Archi |
| 8 | 🟠高 | **euro_fatprot / euro_milk_price（采集已停、前端仍引用）** | 有历史数据；adapter 已 drop（上游 2024 停更，白名单 ceiling 2024-12-31） | 前端仍引用 → 图表将永久停留在 2024 数据且无更新 | 前端下线或标注"源停更"；确认 euro_milk 是否用 FAO 替代 | Cody+Tessa+Rex |
| 9 | 🟡中 | **Brazil ipea\_\* 冻结簇（7 表）** | ipea*abate12*\*×8、ipea_ifs12、ipea_deral12（每表 351~615 行，停 2026-03） | 仅 ipea_abate12_abqubo12 + ipea_deral12_prbgo12 被消费；ipeadata.gov.br 整站不可达已冻结 | 维持冻结+白名单，前端明确"冻结源"标识 | Tessa+Cody+Rex |
| 10 | 🟡中 | **FAO faostat_trade** | 12,814 行 / 2024-01（stale 974d，annual_slow） | 前端仅消费 fao_prices；faostat_trade 落地后无任何图表消费 | 登记为"储备数据"或补图；监控已覆盖可放心 | Tessa+Cody |
| 11 | 🟡中 | **USA 低价值小表** | exchange*rate(11)、usda_slaughter*\* 汇总小表(6~46 行)、nass_crop_progress(52,334, 作物 SKIP) | 有数据无消费，价值低 | 保留白名单状态，不投入作图 | Tessa+Cody |
| 12 | 🟡中 | **前端 5 张死引用表（反向缺口）** | japan_production、japan_imports、korea_inventory、mexico_inventory、paraguay_inventory——**库中不存在** | 前端引用不存在的表 → 图表永久空白死代码（优雅降级 []，无报错） | 前端删除死引用或改指 japan*estat*\*/现有表 | Tessa+Rex |
| 13 | 🟡中 | **usda_weekly_meat_production 数据断供** | 仅 13 行 / 停 2025-08-30 | 前端有 USDAWeeklyMeatProductionChart 自取组件，但数据只有 13 行——**图存在、数据断供** | 重跑 fetch_mars 验证；修复抓取缺口 | Rex+Cody+Archi |

## 🏗️ 架构影响评估（Archi）

1. **链路设计成熟**：`index.vue → DashboardForTab → 8 Dashboard → BaseDashboard → 链段组件 → 聚合器(utils/cattle-global) → src/api/market/* → /api/v1/cattle-global/*`；前端 API 常量与后端 router.py 高度对齐；USA/AU/EU 多源合并、SKIP_TABLES 跳垃圾表、大表走 /sample 采样（NASS/欧盟肉类/MLA/乌拉圭周度出肉 4 端点，均为真实抽样非 mock）、单源失败降级 `_degraded`。
2. **7 个"组件内自取数据"入口**（绕过聚合器）：USDAWeeklyMeatProductionChart、FuturesSection、CornWasdeSection、DirectSlaughterSection、DailySummarySection、PastureGraceSection、BrazilLiveCattleSection——隔离大表优点，但 date-range/watch 逻辑分散，曾有静默失败历史（AMS LMR unwrap 已修）。
3. **后端代码隐患（Cody）**：
   - `collectors/__init__.py __all__` 残留 `SouthAfricaCollector`（未定义，`import *` 会 NameError）
   - 通用 `/data/{source}/{table}` **无表名白名单**（系统表也可查，依赖前端自觉）
   - balance_sheet `/{country_code}` catch-all 与 /admin 靠注册顺序规避，脆弱
   - `cattle_global.db` 统一库几乎为空（仅 imf_weo），router 文档声称的"统一入库"未落地
4. **MacroSection 空壳**仍占全球供需 Tab 段位（图表已删），建议移除。

## 🧪 测试覆盖评估（Tessa）

- 覆盖良好：test_data_integrity(17)、test_contract_regressions(18)、test_e2e_link_verification(44)、test_api_integration(37)、test_cattle_global_refactor(83) + 各国专项 adapter/collector + shipping 4 文件 + 前端 vitest。全量 ~350+ 用例。
- **测试与消费双空白区**（几乎无数据完整性用例）：Canada 全源、Australia（aus*\*3 表）、Europe agridata 4 表、Brazil cepea_precos/b3_bgi_futures/b3_beef_stocks/secex_trade/ipea*_8 表、climate 指数簇（pdo/qbo/mei 等 18+ 表）、USA usda*slaughter*_ 汇总表、exchange_rate。
- 已知：根目录 pyproject testpaths=["backend/tests"] 不含 cattle_global 测试，须在 backend/ 下跑才纳入。

## 🚨 SRE 可运维性评估（Rex）

- freshness_scan 覆盖 107 核心表 / 12 频率键，09-02 复跑 **crit=0 / warn=23 / ok=55 / whitelisted=29**，监控语义设计良好（SILENT-ZERO-GUARD 已接入 48 collector）。
- **结构性风险 3 条**：
  1. freshness_scan **无 cron/CI 定时调度**——"CRIT→非零退出码"告警通道无人触发；
  2. **brazil 与 grain_futures 各 12 次采集 FAILED**（近 2 次 0 写入），无人感知；监控栈 docker 未运行、webhook 未配置；SILENT-ZERO-GUARD 上线后 0 次实际触发；
  3. **32 张有数据且被前端引用的表不在 CORE_TABLES**（climate 指数 8、阿根廷 8、欧洲 5、agridata 2、comtrade_trade_by_partner 74,540 行、mla 2、usa 4、korea_hanwoo）——前端展示陈旧无告警。
- 次要：调度时间戳不一致（APScheduler 注册 02:00 vs crawl_log 实际 18:00）；crawl_checkpoint 双写（源DB+unified）有同步失败风险；`/sources/{name}/health` 等运维端点前端未引用。

## 🗃️ 数据质量（Tessa 实测）

- 空表：ipcva_precios_pie、mla_saleyard_prices、mla 旧版 reports_index/saleyards/indicators、uk.\_fetch_state。
- 陈旧（非故障）：faostat_trade 974d、japan_estat 608~974d、IBGE/IPEA 184d、MAGyP 123d、mars 62d、wb_pink_sheet 62d——均为源发布节奏。
- 质量缺陷：argentina ipcva\_\* 列名 latin-1/UTF-8 混编乱码（"Período"→"Per��odo"）；shipping_freight.db / global_psd.db **WAL 未 checkpoint**（只读快照缺 shipping_prices/scfis_futures/psd_raw）；global_psd 表名 psd_data vs psd_raw 命名不一致。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **决策 Canada 数据去向**：补专用 API（canada_federal_slaughter_weekly 等核心 6-8 表）+ 前端图表，或降级采集频率；当前 ~70 万行投入无回报 | 产品+后端 | P0 | 1-2 周 |
| 2 | **清理死代码与滞留数据**：移除 trade_router 死端点（100% 失败）；清理 korea_imports/mexico_exports/paraguay_exports/korea_hanwoo 滞留表；修 collectors/**init** `__all__` SouthAfricaCollector；删 MacroSection 空壳 | Cody | P0 | 1 周 |
| 3 | **复活 FAO 供需 + WASDE 多品种作图**：FaoSection.vue / WasdeSection.vue 挂载或明确下线；同步清理 5 张前端死引用表（japan_production 等） | Archi+Cody | P1 | 2 周 |
| 4 | **修 mars 孤儿表与端点误导**：/mars/daily-summary、/direct-slaughter 改读 mars_daily_summary/mars_direct_slaughter 或重命名端点；euro_fatprot/euro_milk_price 前端标注"源停更" | Cody+Archi | P1 | 2 周 |
| 5 | **监控闭环**：freshness_scan 加 cron/CI 每日调度；复跑 brazil/grain_futures（12 连败）并加专项回归；32 张前端引用表补入 CORE_TABLES；部署监控栈+配置 webhook；修 WAL checkpoint 与 ipcva 编码 | Rex | P1 | 2-4 周 |
| 6 | **补测试空白**：Canada/Australia/Brazil 核心表（cepea/b3/secex/ipea）+ agridata + climate 指数簇数据完整性用例 | Tessa | P2 | 持续 |

---

## ⚠️ 待完善 / 已知局限

- climate 指数簇（~20 表）"信号级引用 vs 独立图表"的界定依赖组件挂载判断，Archi 与 Tessa 视角略有出入，建议以组件树为准做一次逐表核验。
- 前端消费判定基于 grep 代码引用，未做运行时埋点验证（个别图表可能在条件分支中消费）。
- 未核对前端管理端（CattleGlobalPanel 运维页）消费的运维端点是否影响"无消费"判定。
- WAL 只读视图可能低估 shipping/psd 实际行数（Tessa 已标注）。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：后端 268 表→API 暴露矩阵（44 采集器 / 42 源 / 130+ 无专用端点 / 30+ 孤儿表）
- Archi（架构师）原始产出：前端 156 文件 / 16 Tab 图表→API 消费矩阵 + 链路完整性评估（FAO/WASDE 死代码、7 自取入口）
- Tessa（测试专家）原始产出：19 库 370 表 6,355,963 行实测 + 测试覆盖矩阵（~350 用例）+ 数据质量清单（WAL/编码/死引用）
- Rex（SRE 工程师）原始产出：freshness 107 表监控矩阵 + SEV 评级 + 可观测性缺口（无定时调度/12 连败/32 表盲区）

---

---

## 🔁 续：待完善项核查（组件树 + 全库实测复核 · 2026-09-02 下午）

> 初版报告在「待完善/已知局限」中自陈 4 项未闭环（climate 逐表核验、前端消费仅 grep 未运行时验证、未核对运维页、WAL 可能低估行数）。本续节以**组件树挂载 + 全库 `sqlite_master` 实测**闭环，结果对初判形成**重大修正**：初判把"已作图/已挂载"误判为"死代码/未消费"，严重度整体高估。

### 复核方法

- 前端：在 `src/`（非 backend/ 子目录）全量 grep `.vue`/`.ts`，逐组件确认 `<FaoSection>`/`<WasdeSection>`/`<MacroSection>` 是否在 `GlobalDashboard.vue` → `chain-sections.ts` → `index.vue` 路由树中**真实挂载**（而非仅 import 未用）。
- 后端：grep router 定义 + 读 `_base_repositories.py` 白/黑名单逻辑；对 `data/cattle_global/*.db` 跑 `SELECT name FROM sqlite_master WHERE type='table'`。
- 全库：递归扫描工作区所有 `*.db`/`*.sqlite`，核验 11 张争议表（4 滞留 + 5 死引用 + mars 2 孤儿）的存在性；并逐一列出 `cattle_{korea,mexico,paraguay,japan,canada}.db` 真实表清单。

### 结论更正表（初判 → 实测 → 判定）

| # | 初判（报告） | 实测证据 | 判定 |
| --- | --- | --- | --- |
| 4 | climate 指数簇 ~20 表仅信号 meta 引用、无独立图表 | `TropicalSection.vue:401/409/417/435/438`、`DecadalSection.vue:121/124/127/130/220/242`、`TeleconnectionSection.vue:127/138/141/162/170`、`MonitorSection.vue:68`、`MjoPhaseDiagram.vue` 均真实 fetch 并绘图；`climate-base.ts:640-953` 解析全部 | **误判**：除 `romi_daily` 外全部已作图 → 仅 1 表真孤儿 |
| 5 | `FaoSection.vue` 死代码（数据拉了没人渲染） | `GlobalDashboard.vue:156 <FaoSection>` + `chain-sections.ts:95-96,680,690` 注册，经 `index.vue:81` 路由树挂载 | **误判**：已挂载 |
| 6 | `WasdeSection.vue` 死代码（仅玉米作图） | `GlobalDashboard.vue:174 <WasdeSection>` 挂载 | **误判**：已挂载 |
| Archi-4 | `MacroSection` 空壳占段位 | `GlobalDashboard.vue:21` 引入、`:139 <MacroSection/>`，调 `extractFasGatsBeefTrade`(`macro-aggregator.ts:9`)+`getTableData('fas_gats')`(`fetcher.ts:48`) | **误判**：已挂载非空壳 |
| 2(端点) | `trade_router /trade/data` 100% 失败死端点 | 源码已无 `/trade/data`；`trade_router` 现为 QMT 交易路由 `routers/system/easyxt/__init__.py:26`；旧文件仅存 `htmlcov/` 过时快照 | **过时**：端点已删除 |
| 2(滞留表) | `korea_imports(105)/mexico_exports(69)/paraguay_exports(451)/korea_hanwoo(96)` 滞留库内 | 全库扫描**均不存在**；`cattle_korea.db` 仅 `_fetch_state/crawl_checkpoint`、`cattle_mexico.db` 仅 `mexico_slaughter`、`cattle_paraguay.db` 仅 `paraguay_slaughter` | **误判**：表已不存在 |
| Cody-3 | `collectors/__init__.py __all__` 残留 `SouthAfricaCollector` 会 `import *` 崩溃 | `__all__`(`__init__.py:128-173`) 与 `COLLECTOR_REGISTRY`(:81-123) 均无 ZA 条目 | **误判**：已清理 |
| 1 | Canada 全源 **无专用 API** | `canada_router.py` 8 端点(:67-148，注册 `router.py:215`)；但 `farm_prices`/`cattle_inventory`/`cattle_slaughter_pid` 不在其中，仅经通用 `/data/canada/{table}` 可达 | **部分误判**：专用 API 存在，仅 3 张高量表面表未覆盖 |
| 7 | `/mars/daily-summary`、`/direct-slaughter` 端点名=表名但实际读 `ams_lmr_cattle_prices` | `mars_market.py:304/248` 注册无 `/mars` 前缀→实际 `/api/v1/cattle-global/daily-summary`/`/direct-slaughter`；`mars_market_db.py:449,559` `FROM ams_lmr_cattle_prices`；`mars_daily_summary`/`mars_direct_slaughter` 表**存在于 `cattle_usa.db`** 但无任何读取方 | **确认**：端点误导成立；孤儿表存在但无人读 |
| 12 | 前端 5 死引用表（库中不存在） | 全库扫描**均不存在**；`cattle_japan.db` 真实表为 `japan_estat_production`(非 `japan_production`)、`japan_estat_trade`(非 `japan_imports`)；korea/mexico/paraguay 无 inventory 表 | **确认**：死引用成立且 DB 佐证 |
| 5(白名单) | 通用 `/data/{source}/{table}` 无表名白名单 | `router.py:486`；`_safe_table_name`(`_base_repositories.py:922-945`) 仅 `_SYSTEM_TABLE_PREFIXES`(:917)+`_SYSTEM_TABLE_NAMES`(:918-920) 黑名单；源须在 `_ALLOWED_SOURCES`(:874) | **确认**：仅黑名单，任意非系统表可查 |
| 6(统一库) | `cattle_global.db` 统一库几乎为空（仅 imf_weo） | `data/cattle_global/cattle_global.db` 仅 `_fetch_state/imf_weo/sqlite_sequence`，483 行 | **确认** |

### 仍成立的真实前端接线缺陷（去伪存真）

- **5 张死引用表（🟡，DB 佐证）**：`japan_production`(`CountryMidstreamSection.vue:365`+`extractors-core.ts:633,868,1823,1943`)、`japan_imports`(`extractors-core.ts:1355`+`trade-dimension-meta.ts:70,76`)、`korea_inventory`(:885)、`mexico_inventory`(:814)、`paraguay_inventory`(:831)。`korea/mexico/paraguay_inventory` 仅工具层提取、无 `.vue` 渲染→纯死提取；`japan_production` 虽出图但底层表名实为 `japan_estat_production`→永久空白。
- **mars 端点误导（🟠，确认）**：端点读错表，`mars_*` 两表孤儿化于 `cattle_usa.db`。

### 修正后严重度与行动清单

- **分布**：🔴0 / 🟠4（agridata 非牛肉 4 表 / mars 端点误导 / euro_fatprot·euro_milk_price 仍引用停更源 / Canada 3 表未入专用 API+测试空白）/ 🟡5（IPEA 冻结 / faostat_trade / USA 低值小表 / 5 死引用表 / climate 仅 romi_daily 孤儿）/ 🟢5。
- **P0 归零**：原 P0#2（清死代码+滞留表）因端点/表/**`all**` 均已不存在或已清理，**整项作废**；P0#1（Canada 去向）降级为 🟠/P1（专用 API 已存在，仅 3 表缺口）。
- **真实待办（去伪后 · ✅=本轮回填修复）**：
  1. ✅/🔧 **Canada 2 表入专用 API + 补测试**：`farm_prices`/`cattle_inventory` 已加 `canada_router` 专用端点 + 契约测试（数据完整性用例仍空白，P2）。`cattle_slaughter_pid` 经端到端追查确认为 **StatCan PID 32100021 错配**(实为盆栽植物 cube、数据全错),已从适配器映射剔除、库表 DROP(已备份)、专用端点与测试回退——详见《修复执行记录(三)》。
  2. 🟠 **mars 端点（复核为正确，无需改）**：端点按 2026-08-24 治理读 `ams_lmr_cattle_prices` 并在查询层聚合；`mars_daily_summary`/`mars_direct_slaughter`(各 288 行) 为治理前陈旧预聚合孤儿表。端点正确，孤儿表择机删（须备份）。
  3. ✅ **euro_fatprot/euro_milk_price "源停更"标注**：`euro_milk_price` 已补 `badge`（同 `euro_fatprot`）；二者 `note` 原有。
  4. ✅ **清死引用提取分支**：`extractors-core.ts getInventory` 已删 `mexico/paraguay/korea_inventory` case + `japan_production` 降级分支（e-Stat 主路径保留，行为不变）。`japan_imports`/`korea_hanwoo` 降级分支同类未动（低风险）。
  5. 🟡 **通用 `/data` 白名单**：复核确认已有系统表黑名单（\_SYSTEM_TABLE_PREFIXES/\_SYSTEM_TABLE_NAMES），真实数据表浏览属设计预期；维持现状。
  6. 🟢 **climate `romi_daily` 处置**：补图或登记为信号级仅参考（待决策）。
  7. （SRE，未变）freshness 加 cron/CI、修 brazil/grain_futures 12 连败、32 表补监控、WAL checkpoint、ipcva 编码。

### 复核结论

初版报告对"采了不用"的定性**方向正确但量级高估**：真正的前端死代码从"FAO+WASDE+MacroSection+climate 簇+5 死引用"收敛为"**仅 5 死引用表 + mars 端点误导**"两项；"未作图但有数据"的重灾区 Canada 实为"专用 API 已建、仅 3 表未覆盖"。系统健康度优于初判，整体评级维持「有条件通过」但 **P0 阻塞清零**，可执行待办均为 🟠/🟡 级别、无硬阻塞。

### 修复执行记录（2026-09-02 下午 · 已落地）

基于上节复核，对"仍成立"的真实缺陷执行最小、行为保持的修复，并闭环初判的进一步偏差。

**① Canada 3 张高量表面表补专用 API（后端 · ✅）**

- `canada_router.py` 新增 `/farm-prices-raw`(farm_prices, 35 万行)、`/cattle-inventory`(cattle_inventory, 15 万行)、`/slaughter-pid`(cattle_slaughter_pid, 3 万行)，复用 `_query` 模式，SELECT 与前端字段约定对齐。
- 新增契约测试 `test_canada_router_contract.py`（无 DB，锁端点注册防回归）→ **1 passed**；`ruff check`+`format` 通过。

**② 前端 getInventory 死引用分支清理（前端 · ✅）**

- `extractors-core.ts` `getInventory` 移除引用不存在表的 `case 'mexico'/'paraguay'/'korea'`（<country>\_inventory 已从库移除）及 `japan_production` 降级分支；日本保留 e-Stat 主路径。行为不变（这些国家库存图本就由 EmptyState 兜底）。eslint 改动 3 文件 0 error。

**③ euro_milk_price 补"源停更"徽标（前端 · ✅）**

- `CountryUpstreamSection.vue` / `EuropeLiveCattleComposite.vue` 的 `euroMilkPriceMeta` 补 `badge: '源停更'`（与 `euro_fatprot` 一致；`note: EURO_STALE_NOTE` 原有）。

**④ 初判偏差再闭环（复核印证）**

- **mars 端点并非"读错表"**：端点按 2026-08-24 治理正确读 `ams_lmr_cattle_prices` 原始表并在查询层聚合；`mars_daily_summary`/`mars_direct_slaughter`(各 288 行) 是治理前陈旧预聚合孤儿表，非端点错误。端点正确，**无需改**；孤儿表择机删（须先备份）。
- **euro 停更标注已存在**：`euro_fatprot` 有 `badge`+`note`，`euro_milk_price` 有 `note`（本次补 `badge`）——初判"仍引用无标注"不准确。
- **japan_production 图表非死引用**：`CountryMidstreamSection` 实以 e-Stat `japanEstatProduction` 渲染，`k:'japan_production'` 仅布局键——初判"永久空白"不准确。
- **通用 /data 已有系统表黑名单**：`_SYSTEM_TABLE_PREFIXES`/`_SYSTEM_TABLE_NAMES` 已拦系统表，初判"无表名白名单"表述不严谨。

**校验汇总**：后端 `ruff check`+`format` 通过 / 新增测试 1 passed；前端 eslint 改动 3 文件 0 error。

**仍未自动修复（需决策/数据，非阻塞）**：mars 两孤儿表删除（破坏性，须备份）；`getSlaughter` `korea_hanwoo` 死引用（同类，表已不存在，未动）；`japan_imports` 降级分支（e-Stat 为主，未动）；Canada 全源数据完整性测试仍空白（仅加端点契约测试）；freshness 定时调度 / 32 表补监控 / brazil+grain_futures 12 连败（SRE，未变）。

---

---

## 修复执行记录(三):Canada 采集器 Cube ID 错配根因与清理（2026-09-02 晚）

基于《修复执行记录(一)》的 Canada 端点补建,顺藤摸瓜追查"未做图"清单时,发现 `cattle_slaughter_pid` 的 `Variety` 列取值为 `Total potted plants / Indoor potted azaleas / lilies / poinsettias...`、单位 `Number`(株数)——**并非牛屠宰数据**。

### 根因(已确诊)

`canada_adapter.py:TABLES` 中 `32100021 → "cattle_slaughter_pid"` 的 StatCan Cube ID **配错**。PID 32100021 实际是 StatCan 盆栽植物(potted plants)统计 cube;而真正的加拿大牛屠宰数据来自 **AAFC**(`canada_federal_slaughter_monthly` / `_weekly`),前端 `extractors-core.ts` 的 `getSlaughter` 也读 AAFC 表。故该错表**前端不消费**,仅经上一轮补的端点/测试被暴露——这是采集器层 Cube ID 配错导致的数据质量真 bug,非前端接线问题。

### 修复(已落地 · 破坏性操作前已备份)

- `canada_adapter.py`:剔除 `32100021` 映射(加注释说明原因),防再次采集垃圾。
- `cattle_canada.db`:备份至 `cattle_canada.db.bak_20260902_slaughterpid`(80MB)后 `DROP TABLE cattle_slaughter_pid` + `VACUUM`。
- `canada_router.py`:回退 `/slaughter-pid` 端点,注释"3 张表"→"2 张表"。
- `test_canada_router_contract.py` / `test_data_integrity_extended.py`:移除 `cattle_slaughter_pid` 引用(后者顺手清 2 个历史未用变量/导入 lint)。
- 上一轮 `extractors-core.ts` 的 Canada 存栏改指当前 `cattle_inventory`(154k 行, 覆盖至 2026)不受影响,仍生效。

### 校验

`ruff check` 全过;契约测试 `1 passed`。

### 结论与建议

修复后 Canada 屠宰图继续以 AAFC 权威源为准;StatCan 侧无需为该维度另配 PID(冗余且易再错)。建议后续:① 复核 `canada_adapter.TABLES` 其余 PID 是否还有类似错配(尤带 `Variety`/`Species` 等非牛维度的);② `statcan_*` 旧表与 `cattle_*` 新表两套并存问题择机合并。

---

## 修复执行记录(四) · Canada StatCan PID 维度错配全量复核（2026-09-02 14:5x）

承接(三)① 的建议,对 `canada_adapter.TABLES` **全部 18 个 PID 落库表**做维度级错配扫描(高精度法:扫描每表全文本列是否含牛类主体值;严格花卉词检测;排除 NAICS Farm_type 通用轴[1111-1114]与 "Pig crop"/"Lamb crop" 畜牧术语噪音)。

### 发现:6 个错配 PID(含(三)已修的 32100021),系统性迁移转录错误

| PID      | 错配表名                | 真实 cube 主体          | 判定     |
| -------- | ----------------------- | ----------------------- | -------- |
| 32100021 | cattle_slaughter_pid    | 盆栽植物(potted plants) | 已修(三) |
| 32100019 | cattle_calves_inventory | 零牛类值(错配)          | 🔴 剔除  |
| 32100150 | dairy_farm_count        | 生猪(hogs/pigs)         | 🔴 剔除  |
| 32100160 | dairy_stats             | 生猪(hogs/pigs)         | 🔴 剔除  |
| 32100203 | beef_carcass_grades     | 生猪胴体(hogs)          | 🔴 剔除  |
| 32100143 | beef_supply_balance     | 羊(sheep/lambs)         | 🔴 剔除  |

**良性(保留 1 张)**:`cattle_supply_balance`(32100020) 的 `Farm_type` 含 `[1114] Greenhouse, nursery and floriculture` 仅为 NAICS 轴噪音,同列另有 `Beef cattle ranching [112110]`/`Dairy cattle [112120]` → 真牛数据,保留。

### 根因

`canada_adapter.py` 的 PID→表名映射是"迁移自 `cattle_global/src/canada/download_csv.py`"时**人工转录错误**:把 5 个猪/羊类 StatCan cube 的 PID 错写成 cattle/dairy/beef 语义的表名。落库后数据主体与表名语义完全不符(如 `beef_carcass_grades` 全表是 `All hogs and pigs` / `Sows farrowed` / `Pig crop`)。

### 修复(已落地 · 删前已备份)

- `canada_adapter.py`:剔除 5 个错 PID(32100019/32100150/32100160/32100203/32100143),每条加注释说明真因;顶部注释更新为"现余 12 有效 PID"并加**新增 PID 前必须做维度校验**的护栏说明。
- `cattle_canada.db`:备份至 `cattle_canada.db.bak_20260902_pidmismatch`(78MB)后 `DROP TABLE` 上述 5 张 + `VACUUM`。
- 无需改测试/路由:5 张错表均无前端引用、无专用端点(`canada_router` 仅 farm_prices/cattle_inventory)、未被 `test_data_integrity_extended` 引用 → 删除零风险。

### 校验

`ruff check` 全过;复跑维度扫描 → SPECIES 错配 **0**、仅剩 1 张良性轴噪音;加拿大相关测试 **221 passed**(含契约+完整性)。

### 结论

Canada StatCan 采集器 PID 映射隐患已**系统性清零**(累计剔除 6 个错配 PID,余 12 个有效)。这是(三)发现的同类 bug 的护栏性收口——今后新增 PID 须先验证落库主体语义,杜绝"表名 cattle 实为 hogs"式错位。

---

## 修复执行记录(五) · 全列扫描再揪 4 张错配（skill 扫描器收口，2026-09-02 15:0x）

(四)用手写 v2 扫描(仅查候选维度列)判 12 张余表全过。为加固护栏,将"维度级错配扫描"沉淀为可复用 skill `statcan-pid-mismatch-scan`,其扫描器**扫描每张表全部文本列**而非仅候选列。复跑时又揪出 **4 张 v2 漏判的真错配**(主体藏在非候选列),人工坐实全是迁移转录错配:

| PID | 错配表名 | 真实 cube 主体(实测维度) | 应为 |
| --- | --- | --- | --- |
| 32100041 | cattle_live_exports | 家庭收入(Major_source_of_household_income / UOM=Households) | 活牛出口 |
| 32100042 | cattle_live_imports | 玉米/大豆种植面积产量(Harvest_disposition / Type_of_crop=Total corn for grain) | 活牛进口 |
| 32100127 | monthly_slaughter | 油菜/大豆压榨制油(Process=Seed crushed / Commodity=Canola,Soybean / Tonnes) | 月度屠宰 |
| 32100256 | red_meat_supply | 谷物供给(Type_of_crop=Wheat/Oats/Barley/Canola / Bushels) | 红肉供给 |

**删前引用核验(关键)**:前端 grep `cattle_live_exports/imports/red_meat_supply` 零命中;`monthly_slaughter` 的命中是 **Uruguay `inac_monthly_slaughter_*` 表名的子串误报**,与 Canada 表无关。后端仅 `canada_adapter.py` 自身引用。故 4 张删除零风险(加拿大活牛进出口/月度屠宰/红肉供给的正确数据来自 AAFC `canada_federal_slaughter_monthly` 等,不经这些错 PID)。

### 修复(已落地 · 删前已备份)

- `canada_adapter.py`:剔除 4 个错 PID(32100041/32100042/32100127/32100256),每条加注释;顶部注释更新为"**现余 8 有效 PID,累计剔除 10 个错配**"。
- `cattle_canada.db`:备份至 `cattle_canada.db.bak_20260902_pidmismatch2`(78MB)后 `DROP TABLE` 上述 4 张 + `VACUUM`。
- 无需改测试/路由(同(四)零风险论证)。

### 校验

`ruff check` 全过;skill 扫描器复跑 → **WRONG-CUBE = 0**(仅剩 1 张良性 NAICS 轴噪音 `cattle_supply_balance`);加拿大相关测试 **221 passed**。

### 结论

Canada StatCan 采集器 PID 映射隐患**彻底清零**:原始转录 18 个 PID,累计剔除 **10 个错配**(盆栽植物/牛犊/生猪×3/羊/家庭收入/玉米大豆/油菜压榨/谷物供给),**余 8 个有效**(cattle_farm_meat_prod/cattle_inventory/cattle_supply_disp/livestock_value_head/farm_prices/frozen_meat_stocks/cattle_supply_balance/cattle_beef_trade)。该"维度级错配扫描"已固化为 skill,新增 PID 前须跑一遍扫描器做主体校验。

---

---

## 修复执行记录(六) · Canada PID 错配 CI 闸门 + statcan\_\* 双表合并（2026-09-02 15:3x）

承接(四)(五)收口的两项遗留：① 为 8 个有效 PID 补 CI 闸门自动跑错配扫描；② 合并 `statcan_*` 旧表与 `cattle_*` 新表。

### ① Canada StatCan PID 错配 CI 闸门（Task A · ✅）

- 新增 `backend/src/apps/crawler/cattle_global/tests/test_canada_pid_no_mismatch.py`：每次跑后端测试套件都对 `canada_adapter.TABLES` 的**全部 8 个 PID 落库表**重跑维度错配扫描（与 skill `statcan-pid-mismatch-scan` 同口径——牛类主体关键词命中判定），断言每个 cattle/beef/dairy 语义表确实含牛类主体值；并断言 8 个已验证 PID 全部仍在 `TABLES`（防静默删除已验证源）。
- DB 缺失时 `pytest.skip`（纯净 CI 无数据不误报），有数据时硬守。今后任何人改 `canada_adapter.TABLES` 加错配 PID → 测试直接 FAIL，强制 review。
- **先验证后落地**：扫 8 张已验证表确认 WRONG-CUBE=0（无假阳性），才把该判定固化进测试。
- 校验：`ruff check` 通过；新测试 **2 passed**；加拿大相关测试 **223 passed**（含契约+完整性+本闸门）。

### ② statcan*\* 旧表 vs cattle*\* 新表合并（Task B · 部分完成 + 待决策）

实测推翻"两套并存可 blind drop"假设：DB 中 `statcan_*` 表**并非孤儿**，而是旧管线 `canada_collector.py` 仍在写入的 9 张表，被 `canada_router.py`（3 端点）/ `data_cleaner.py`（9 表）/ `_base_repositories.py` / 前端 `extractors-extended.ts`（crop_acreage/seed_crush/farm_product_prices）/ `extractors-core.ts`（存栏分类+13 省+livestock_value 回退）**生产消费**。

维度实测（`cattle_canada.db`）：

- `cattle_inventory`(154,662) 是 `statcan_cattle_inventory`(23,645) 的**严格超集**：同 GEO×Livestock×Survey_date×Farm_type，640 个旧键 0 缺失，且新表多 6 类（Dairy cows / 各 Heifers 等）→ 可安全切换。
- `livestock_value_head`(40,047) 是 `statcan_livestock_value_per_head`(880) 严格超集（22 旧键 0 缺失），但新表多 32 个**非牛类**畜牧维度（猪/禽/羊）→ 盲接会污染"牛头均价值"图，保留旧表作回退更安全。
- 其余 `statcan_crop_acreage / seed_crush / hog_* / sheep_supply_disp` **无 `cattle_*` 等价表**，是真实作物/生猪/羊数据，前端图表在用。

**已做（安全子集 · ✅）**：前端 `extractors-core.ts` 两处原以 `statcan_cattle_inventory` 为**主源**的取数（存栏分类 ~1489、13 省 ~1610）改为优先 `cattle_inventory`、空则回退 `statcan_*`（与其余 2 处已改逻辑一致）。行为保持（严格超集），数据量/覆盖提升。eslint 0 error；extractors-core 前端单测 48 passed。

**待人类决策（非阻塞，勿盲 drop）**：完整"合并"需停更旧 `canada_collector.py` 并整体迁移其 9 张表——其中 5 张无 `cattle_*` 等价表，盲删会破坏生产图表。建议路径（需 lead 拍板）：(a) 保留旧管线作"作物/生猪/羊储备"，仅把 4 张有 `cattle_*` 等价表逐步前端切换并废弃旧写入；(b) 或正式下线旧 collector，把作物/生猪/羊需求并入新 adapter 的等价 PID。本报告维持「有条件通过」，Task B 标记 🟡 部分完成、余下为决策项。

### ⑦ statcan*\* 并入新 cattle*\* 管线（Task B 收口 · ✅ 4 张等价表已合并）

用户决策「并入新的」→ 执行完整合并，**仅限有 `cattle_*` 等价表的 4 张**；5 张非牛类 `statcan_*` 无新等价表，保留为只读遗留（见末段）。

**数据事实（`fetch_state` 揭示真实写入者）**：`statcan_*` 为旧 collector 的 `dataset=表名` scheme 写入，**已无活跃写入者**；活跃 `canada_adapter.fetch_canada` 用 `dataset=PID` scheme 写入 `cattle_*`。故 `statcan_*` 实为冻结遗留快照。语义粒度（REF_DATE×GEO×Livestock/Farm_products）覆盖实测 4 对均 `missing_in_new=0`（严格超集，可安全切换）。

**代码重指向（4 张等价表 → 新表）**：

- 后端 `canada_router.py`：3 端点 `/inventory`·`/farm-prices`·`/supply-disposition` 改读 `cattle_inventory`·`farm_prices`·`cattle_supply_disp`。
- `canada_collector.py`：`_TABLES` 元数据从 9 张 statcan 改为实际写入的 8 张 `cattle_*` + 2 张 AAFC 屠宰（消除"声明 statcan 却写 cattle"的错位声明）。
- `data_cleaner.py` CLEANING*RULES：4 条 statcan* 规则改名 `cattle_*`/`farm_prices`。
- `_base_repositories.py` canada `tables`：4 张改名。
- `freshness_scan.py`：`statcan_cattle_inventory`→`cattle_inventory`，并补 `cattle_supply_disp`/`livestock_value_head`/`farm_prices` 新鲜度跟踪。
- `tests/test_data_integrity_extended.py`：移除 3 处 `statcan_cattle_inventory` 断言（改由 `cattle_inventory` 守卫）。
- 前端 `extractors-core.ts`：移除 4 处 `statcan_cattle_inventory` 回退（直接读 `cattle_inventory`）；`statcan_livestock_value_per_head` 回退→`livestock_value_head`。
- 前端 `extractors-extended.ts`：`statcan_farm_product_prices`→`farm_prices`（`crop_acreage`/`seed_crush` 保留）。
- 前端 `data-cleaner.ts`：4 条规则改名；`country.ts`/`midstream-labels.ts` 注释更新；`extractors-core.test.ts` mock 键 `statcan_cattle_inventory`→`cattle_inventory`。

**DB（破坏性 · 已按铁律备份）**：`cp` 备份 `cattle_canada.db` → `cattle_canada.db.bak_20260902_merge_163358`(72MB)；`DROP` `statcan_cattle_inventory` / `statcan_cattle_supply_disp` / `statcan_livestock_value_per_head` / `statcan_farm_product_prices`；清理对应旧 scheme `fetch_state` 4 行；`VACUUM`。**DB 零数据损失**：4 张表均被 `cattle_*`/`farm_prices` 严格超集覆盖。

**保留的 5 张非牛类 `statcan_*` 表（决策外 · 未 drop）**：`statcan_crop_acreage` / `statcan_seed_crush` / `statcan_hog_carcass_grades` / `statcan_hog_stats` / `statcan_sheep_supply_disp` —— 无 `cattle_*` 等价表，且 hog/sheep 无前端消费者、crop/seed 图表在用；属肉牛系统之外的遗留数据，已无活跃采集器写入。保留为只读遗留，待 lead 决定：(a) 加新 adapter PID 纳入新管线，或 (b) 下线对应图表。未 drop 以避免破坏生产图表/数据损失。

**校验**：后端 **218 passed**（含 `test_canada_pid_no_mismatch` / `test_data_integrity_extended` / `test_canada_router_contract`）；`ruff` 全过；前端 `eslint` 0 error；`extractors-core` 单测 **48 passed**。

**补充（图表脚本收口 · 合并当日收尾复查发现）**：`scripts/generate_cattle_charts.py` 的 `canada.tables` 标签映射仍列 4 张已 DROP 表名，且该 dict **键被直接用作库表标识**（`SELECT * FROM "{table}"` 于 `cattle_canada.db`，无 try/except，命中缺失表会整体崩溃）。已同步改名 `livestock_value_head` / `cattle_supply_disp` / `cattle_inventory` / `farm_prices`，5 张非牛类 `statcan_*` 保留不动。`py_compile` 通过；9 个 canada 键全部在 `cattle_canada.db` 存在（MISSING: NONE）。至此生产代码路径（后端 router/collector/cleaner/repositories/freshness/tests、前端 extractors/cleaner/types/labels、图表脚本）对 4 张等价表的重指向**全部完成**。

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
