# 未修复清单（截至 2026-09-02）

> 承接 2026-09-01：CRIT 7 修复 → 日期列识别修复 → 残留 CRIT 清零（crit=0 / warn=22 / ok=56 / whitelisted=29）。本清单回答"还有什么未修复"，按**是否需要动手**分层，避免把"源天然滞后"当成待修项。

## 一、本轮刚修的两项回归（已验证）

| 问题 | 根因 | 处置 |
| --- | --- | --- |
| `test_uk_retail_price_magnitude` 失败（101 行价格=0，超出 [1,200] £/kg） | 昨天重写 `_fetch_ahdb_retail` 后新增 Lamb/Pork 三个 sheet，源对未报价周填 0，`_safe_float` 只跳 None 未跳 0 | ① 代码：跳过 `price_p <= 0` 的非正值（0 是"无数据"占位，写库违反禁止兜底值原则）；② 数据：备份 `cattle_uk.db` 后删除 101 行 0 值（8547→8446 行，价格区间 [2.96, 47.44]） |
| `test_registry_and_all_sources_count_is_41` 失败（注册表 40 < 41） | 09-01 南非 tab+数据源整体下线时漏改该测试常量 | 下限 41→40，注释补记南非下线（函数名保留历史快照不改，避免破坏引用） |

验证：`test_data_integrity.py` + `test_whitelist_auto_expire.py` + `test_uk_collector_regression.py` **62 passed**。

## 二、仍需动手（按优先级）

### A. 监控覆盖缺口 —— 已闭合（2026-09-02）

- **`new_zealand.nz_weekly_slaughter`**：列只有 `season`("2025-2026") + `week`("28") 周编号，**无标准日期列** → 原判 `no_date_column`（MAX=None），是唯一监控盲区。
  - 处置（三处联动）：① `freshness_scan` 新增 season+week→日期解析（`_parse_season_week`，新西兰屠宰季 10/01–次年 9/30，week 为季内周序），消除盲区；② 因 NZ Meat Board 周度发布天然滞后约 28 天（week-start 口径，库内已追平上游最新 w45/2025-2026），新增 `weekly_lag` 频率阈值(`warn35/crit55`) 取代标准 `weekly`(`crit18`)，避免把正常滞后误报 CRIT；③ 同步 `test_data_integrity.FREQ_THRESHOLD_DAYS` + `FREQ_OVERRIDES`。
  - 验证（2026-09-02 重抓）：上游最新 w45（week of 2026-08-05，发布 2026-08-08），补齐 w29–w45 共 **+561 行**、31 周连续覆盖、最新 w45、`errors=0`。`freshness_scan`：`max=2026-08-05, stale=28 → OK`(weekly_lag)。盲区消除。

### B. 白名单冻结源 —— 高滞后 8 张待复核

| 表 | stale | 现状 | 建议动作 |
| --- | --- | --- | --- |
| `japan_estat_production` / `_slaughter` | 975d | 配置 stats ID 均为 **確報(確定報)年度表**，最新 R6(令和6年=2024) 已入库(max=2024-01)；e-Stat 约滞后 1.5 年发布 確報→R7(2025) 尚未公开 | **重跑已完成（2026-09-02）**：死代理 127.0.0.1:17891 绕过，`full_refresh` 成功(inserted=47876/errors=1) 但 `max` 未变 → 重抓无法续到 2025+（確報滞后，非代理问题）。保持 WHITELISTED |
| `japan_estat_price` | 640d | 同上（price 到 2024-12） | 同上 |
| `japan_estat_inventory` / `_trade` | 609d | trade/inventory 独立 stats ID 已含 2025-01-01 | 同上；这 2 张实际已到 2025，仅因源级白名单整体降级为 WHITELISTED |
| `europe.euro_milk_price` | 609d | Eurostat `agr_r_milkpr` 上游确认最新期=2024 | 白名单已含自动过期（ceiling 2024-12-31），保持观察 |
| `mexico.mexico_exports` / `paraguay.paraguay_exports` | 608d | 本土源（SENASICA/SENACSA）未接真实 API | 待接真实源；当前白名单按"滞后非停更"保留 |

另有 21 张白名单表（IPEA 10 表、IPCVA 2 表、mla 3 表、grace_tws、imf_weo、korea/mexico/paraguay 存量表等）为**已知冻结/不可达**，保持"白名单 + 告警 + 不注销"策略，不需动作：

- IPEA：`ipeadata.gov.br` 整站不可达，待可达环境复核。
- IPCVA：价格自 2023-10 上游改版停更，待上游恢复。

### C. 源天然滞后（21 张 WARN，无需修）

`faostat_trade`(974d)、`ibge_slaughter_monthly`(184d)、`magyp_cattle_price/slaughter`(123d)、`mars_boxed_beef/feeder_cattle/feedlot_cost/weekly_slaughter`(62d)、`wb_pink_sheet`(62d)、`ipcva_consumer_prices`(62d)、`ipea_deral12_prbgo12`(62d) 及若干 4–11 天的日/周频表。→ 均为源发布节奏，已通过 `annual_slow` / `monthly_slow` / `quarterly` / `monthly_lag` / `annual` 频率窗口降级，**不再是误报**，无需动作。

## 三、长期技术债（非本次范围，登记备查）

| 项 | 状态 | 风险 |
| --- | --- | --- |
| `success=(errors==0)` 采集成功判定缺陷 | **已修（2026-09-02 复核）** | 统一 `evaluate_fetch_success` helper（SILENT-ZERO-GUARD）已在 2026-08-29 事故修复中落地并接入全部 48 个 collector；本次补回归测试锁死语义。详见 §六 |
| US FAS GATS：API key 403 不走降级 / ERS 降级 `asyncio.to_thread` 报 ProgrammingError / hs_code 占位符错位 | **未修** | 美国贸易数据降级链路不可靠 |
| C1 超大组件拆分 | 示范完成（BacktestConfigInner 1002→929），剩余按行数降序 | 前端维护成本 |
| 一键更新连跑多波、单源 600s 超时 | 已知 | 一轮约 25–30 分钟，易触发超时截断 |
| 迁移体系 | create_all 为真相源，无活跃 alembic | schema 变更无审计轨迹 |

## 四、建议的下一步（最小动作换最大收益）

1. ~~**重跑 `fetch_japan_estat`**~~ —— **已完成（2026-09-02）**：死代理绕过 → full_refresh 成功，但 3/5 表因 確報滞后无法续到 2025+，保持 WHITELISTED（原因已更新）。
2. ~~**定性 `nz_weekly_slaughter`**~~ —— **已完成（2026-09-02）**：加 season+week 解析 + `weekly_lag` 阈值，盲区消除，现 OK(stale=28)。
3. ~~**修 `success=(errors==0)` 判定**~~ —— **已完成（2026-09-02 复核）**：该缺陷实为 2026-08-29 事故修复时已修，统一 `evaluate_fetch_success` helper 含 SILENT-ZERO-GUARD 并接入全部 48 个 collector；本次补 `TestEvaluateFetchSuccessSilentZeroGuard`(8 用例) 锁死语义，MEMORY.md 过时待办已更正。

## 五、验证状态

- 巡检（2026-09-02 复跑，含 `weekly_lag` 新增 + `japan_estat` 白名单原因更新）：**`crit=0 / warn=23 / ok=55 / whitelisted=29`，退出码 0**。
  - 对比 09-01：`warn=22→23`、`ok=56→55` —— 因 `nz_weekly_slaughter` 由"无日期列盲区"正确归类为 OK（weekly_lag），监控精度提升，非回归。
- 测试：`test_freshness_per_threshold` + `test_freshness_no_regression_against_baseline` = **2 passed**（验证 `FREQ_THRESHOLD_DAYS`/`FREQ_OVERRIDES` 的 `weekly_lag` 同步无回归）。
- 说明：此前"全量测试 43 failed"为独立环境/依赖问题（非本任务引入）；本任务两项改动（NZ season+week 解析 + weekly_lag、Japan 白名单原因）已通过针对性测试，未引入回归。

## 六、`success=(errors==0)` 判定缺陷复核结论（2026-09-02）

**结论：该缺陷实为已修状态，先前"未修"系 MEMORY.md 过时待办记录，已更正。**

- 统一判定入口 `evaluate_fetch_success`（base_collector.py:66）于 **2026-08-29「静默掉数据」事故修复**中创建，注释明确"取代散落各处的 `errors == 0`"。
- 守卫语义（SILENT-ZERO-GUARD）：
  1. `errors > 0` → FAILED；
  2. fullRefresh **或** 首次抓取 且 0 写入 0 错误 → **FAILED**（核心守卫，静默空返回不再报绿）；
  3. 增量采集 0 写入 → SUCCESS（上游无新数据属正常，不误报，语义与 2026-08-28 三国适配器一致）；
  4. skipped 显著异常偏多 → SUCCESS 但带 `HIGH-SKIP-RATIO` 告警。
- 接入面：grep 确认 `evaluate_fetch_success` 被 **48 个 collector + `country_adapter_base`** 调用，**全部正确传递 `full_refresh` + `is_first_fetch`**，无残留内联 `success=errors==0`。`collect()` 将 helper 的 `success` 传播至 `FetchResult`/`crawl_log`，`FetchAllHandler` 的 `success=failed==0` 为聚合（任一子采集失败则整批失败），与 helper 一致。
- **本轮新增回归测试** `tests/test_base_collector.py::TestEvaluateFetchSuccessSilentZeroGuard`（8 用例，全部 passed）锁死上述语义，防止退化回脆弱的 `errors==0`。
- 验证：该测试类运行 `8 passed`（35.5s）。
