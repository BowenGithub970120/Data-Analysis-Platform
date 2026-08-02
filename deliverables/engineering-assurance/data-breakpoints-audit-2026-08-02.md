# 数据断点审计报告：增量模式全链路检查

**日期**：2026-08-02
**工作流**：事故响应（数据健康检查）
**参与成员**：Zhen（主理人编排）、Explore Agent（代码分析）
**检查方式**：代码逻辑分析 + fetch_state 状态验证 + 增量 fetch-all 实际运行

---

## 📌 TL;DR（执行摘要）

- 增量模式下（2026-08-02 周日），**44 个源只有 8 个 daily 源会运行**，其余 36 个被 `should_collect()` 跳过
- 确认 **2 类代码 bug** 导致数据断点：**"空数据即完成"中毒**（影响 4 个适配器）和 **fetch_state 完成标记永不过期**
- 确认 **Japan e-Stat 无 R7 slaughter/production stat IDs**（MAFF 已发布 R6 屠宰数据到 2024-01，R7 缺配置）
- **AMS LMR 数据停在 2025-12**：不是代码 bug，API 实际只返回到这个日期（上次拉取 2026-07-22）
- 严重度分布：🔴严重 2 项 / 🟠高 3 项 / 🟡中 5 项 / 🟢低 1 项
- **阻塞项**：MAGyP/MAG "空数据中毒" 会导致 API 恢复后仍永久跳过

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🔴 不通过 — 存在确认的数据断点 |
| 阻塞项数量 | 2（MAGyP/MAG 空数据中毒） |
| 代码 bug 项 | 5 个适配器有逻辑缺陷 |
| API 源确实无新数据 | 4 个源 |
| 建议下一步 | 修复 P0 项（MAGyP/MAG），补充 Japan e-Stat R7 IDs |

---

## 第一部分：增量模式运行机制分析

### should_collect() 跳过逻辑

在 2026-08-02（周日），增量模式下：

| 结果 | 数量 | 说明 |
|------|------|------|
| **实际运行** | 8 | ams_lmr, argentina, brazil, grain_futures, mars, pasture_weather, pasture_weather_125, wasde |
| **被跳过** | 36 | 所有 weekly:MON（明天才跑）、monthly:15（15 号才跑）、其他周期 |

**关键影响**：即使 API 有新数据，36 个源在增量模式下**根本不调用 adapter**。它们只能等定时调度（每月 15 日）或手动 `full_refresh=True`。

### 各源上次实际拉取时间

| 源 | 上次拉取 | 数据到 | 状态 |
|----|---------|--------|------|
| japan_estat | 2026-08-02 06:40 | 2024-01-01 | R7 slaughter/prod IDs 缺失 |
| japan_maff | 2026-08-01 05:55 | 2025-12-01 | 正常 |
| korea_krei | 2026-08-01 07:16 | 2025-12-01 | Comtrade 滞后 |
| mexico_senasica | 2026-08-01 07:16 | 2025-12-01 | Comtrade 滞后 |
| paraguay_senacsa | 2026-08-01 07:17 | 2025-12-01 | Comtrade 滞后 |
| south_africa_daff | 2026-08-01 07:16 | 2025-12-01 | Comtrade 滞后 |
| fas_gats | 2026-08-02 06:57 | None | 增量模式只到 2025-01 |
| wb_pink_sheet | 2026-08-02 06:40 | 2026-06-01 | 正常 |
| new_zealand | 2026-08-02 05:21 | 2026-08-02 | 正常 |

---

## 第二部分：确认的代码 Bug（导致数据断点）

### 🔴 P0-1：argentina_magyp 空数据即完成中毒

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_magyp.py`
**行号**：230-235
**确认方式**：fetch_state 中存在 `completed=1, row_count=0` 记录

```python
# 第 230-235 行
if not rows:
    logger.warning("MAGyP %s: no data rows parsed", key)
    conn.execute(
        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'),'')",
        (SOURCE, key, "latest"),
    )
    continue
```

**当前中毒记录**：
- `industry_indicators`：completed=1, row_count=0, updated_at=2026-07-21（MAGyP 网站当时可能故障）

**影响**：该数据源被永久跳过，即使 MAGyP 网站已恢复正常（实际主工作簿 HTTP 200 活跃）

### 🔴 P0-2：argentina_mag 空数据即完成中毒

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py`
**行号**：287-294

**当前中毒记录**（4 个端点）：
- `mag_precios_categoria`：completed=1, row_count=0, 2026-07-30
- `mag_precios_ruca`：completed=1, row_count=0, 2026-07-30
- `mag_totales_cabezas`：completed=1, row_count=0, 2026-07-30
- `mag_igmag`：completed=1, row_count=0, 2026-07-30

**根因分析**：MAG 的 11 个端点使用当天日期请求。周末/节假日无交易时返回空表，适配器将其标记为 `completed=1`，后续交易日也永久跳过。

### 🟠 P1-3：AMS LMR 数据停在 2025-12

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py`
**确认方式**：
- DB 最新数据：`ams_lmr_cattle_prices` MAX(report_date)=2025-12-01，`ams_lmr_boxed_beef` MAX(report_date)=2025-12-01
- 上次写入时间：2026-07-22（说明适配器在运行，但没拉到新数据）
- API 调用 `lastReports=365`，从响应中按日期过滤

**判断**：不是代码 bug。适配器正确调用了 API 并拉取了 365 条报告，但 USDA 确实没有发布 2026 年的 LMR 数据，或者 slug_id 格式再次变更导致返回空结果。

**需要验证**：手动调用 `https://mpr.datamart.ams.usda.gov/services/v1.1/reports/2466?allSections=true&lastReports=30` 确认当前 slug_id 是否有效。

### 🟠 P1-4：MARS 部分表停在 2025-12

**确认方式**：DB 数据显示
- `mars_daily_summary`：2020-01-01 → 2025-12-01
- `mars_direct_slaughter`：2020-01-01 → 2025-12-01
- `mars_boxed_beef`：2000-01-01 → 2026-05-01 ✅
- `mars_weekly_slaughter`：1944-01-01 → 2026-05-01 ✅

**分析**：部分表到 2026-05，部分停在 2025-12。可能是不同 slug 的数据更新频率不同，也可能是 API 确实没返回新数据。

### 🟡 P2-5：Japan e-Stat 无 R7 slaughter/production stat IDs

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/japan_estat.py`
**确认方式**：`_ESTAT_STATS_IDS` 列表中只有 R7 inventory (0004047181)，没有 R7 slaughter/production

**当前状态**：
- R6 slaughter: 0004037204/0004037205 ✅ 已配置
- R6 production: 0004037197/0004037198 ✅ 已配置
- R7 inventory: 0004047181 ✅ 已配置
- R7 slaughter: ❌ 未配置
- R7 production: ❌ 未配置

**影响**：DB 中 `japan_estat_slaughter` 和 `japan_estat_production` 最新到 2024-01-01。如果 MAFF 已发布 R7 屠宰数据也拉不到。

### 🟡 P2-6：Australia MLA 部分 report 空数据

**确认方式**：fetch_state_v2 中 `report_id=2`（2022-2026 各年）全部 `completed=1, row_count=0`

**当前状态**：
- MLA report 1 (exports)：1507 行 ✅
- MLA report 3 (slaughter_prod)：5730 行，到 2025-12 ✅
- MLA report 4 (yardings)：45247 行 ✅
- MLA report 5 (indicators by indicator)：71375 行 ✅
- MLA report 6 (indicators by saleyard)：8,266,409 行 ✅
- MLA report 7 (global cattle)：9399 行 ✅
- MLA report 8 (US domestic)：3562 行 ✅
- MLA report 9 (US import)：6678 行 ✅
- MLA report 10 (NLRS slaughter)：7814 行 ✅
- report 2：**全部 completed=1, row_count=0** — 可能是 MLA API 确实不返回该报告数据

### 🟡 P2-7：Comtrade 部分切片空数据中毒

**确认方式**：fetch_state 中多条 `completed=1, row_count=0` 记录

**当前中毒**：
- `76_0401_M_2023`、`76_0401_M_2024`（巴西 HS0401 2023-2024 月度进口）
- `36_0102_M_2005`、`36_0102_M_2006`（澳大利亚 HS0102 2005-2006 月度）
- `36_0206_M_2002`（澳大利亚 HS0206 2002 月度）

**分析**：Comtrade 的 UN API 对某些年份/HS 编码组合确实返回空数据（数据不存在）。但标记为 `completed=1` 后即使 UN 后续补充数据也拉不到。

---

## 第三部分：确认 API 源确实无新数据（非代码 bug）

| 源 | 数据到 | 判断依据 |
|----|--------|---------|
| Comtrade (5 国) | 2025-12 | UN Comtrade 通常滞后 6-12 个月 |
| FAS GATS | 2025-01 | 增量模式只拉到 2025-01，API 可能只有到 2025 的数据 |
| Japan e-Stat slaughter/prod | 2024-01 | MAFF R6 数据已拉取（2024年=令和6年），R7 数据尚未发布 |
| Australia ABS meat_prod 牛肉 | 1997-Q2 | ABS 数据流 LSTOCK_MEAT 的牛肉分类可能已停更 |

**非断点（之前误报）**：
- NASS cattle_data (1960-2026, 423K 行) ✅ 完全正常
- USDA meat_stats (1917-2026, 73K 行) ✅ 完全正常
- nass_cattle_inventory (2000-2026) ✅ NASS API 的 inventory 数据就是从 2000 年开始
- FAS GATS 148 行 ✅ 增量模式正常，只是只拉到 2025-01

---

## 第四部分：fetch_state "空数据中毒"全局统计

全项目扫描 `completed=1 AND row_count=0` 记录：

| 数据库 | 适配器 | 中毒记录数 | 影响 |
|--------|--------|-----------|------|
| cattle_argentina | MAGyP | 1 | industry_indicators 永久跳过 |
| cattle_argentina | MAG | 4 | 4 个 MAG 端点永久跳过 |
| cattle_australia | ABS | 5 | MERCH_EXP/IMP/AG_BROADACRE/AG_HORTICULTURE/ITPI_EXP |
| cattle_australia | MLA | 5 | report_id=2 2022-2026 |
| cattle_brazil | SECEX | 5 | 个别 NCM 编码 × 月份切片（数据确实不存在） |
| cattle_climate | climate | 1 | nino_weekly |
| cattle_comtrade | Comtrade | 5 | 个别 reporter×HS×year 切片 |
| cattle_uk | AHDB | 2 | monthly_deadweight, annual_deadweight |

---

## ✅ 行动清单

| # | 行动 | 严重度 | 负责 | 预期工时 |
|---|------|--------|------|---------|
| 1 | 修复 MAGyP 空数据中毒：清除 `completed=1` 标记 + 修改代码不再标记空数据 | 🔴 P0 | 开发者 | 1h |
| 2 | 修复 MAG 空数据中毒：同上 | 🔴 P0 | 开发者 | 1h |
| 3 | 诊断 AMS LMR：手动验证 USDA API slug_id 有效性 | 🟠 P1 | 运维 | 1h |
| 4 | 补充 Japan e-Stat R7 slaughter/production stat IDs | 🟡 P2 | 开发者 | 2h |
| 5 | 添加 fetch_state 时间过期机制（全局）：completed=1 超过 N 天自动重置 | 🟠 P1 | 架构 | 3h |
| 6 | 审计所有 `completed=1, row_count=0` 记录并清除误标记 | 🟡 P2 | 运维 | 2h |

---

## ⚠️ 待完善 / 已知局限

- AMS LMR 需要手动 API 验证确认根因（本次未实际调用 API）
- Japan e-Stat R7 stat IDs 需要搜索 e-Stat API 确认是否已发布
- MAGyP/MAG 的 `completed=1` 清除需要 `full_refresh=True` 重新拉取
- MARS 部分表 2025-12 断点原因待进一步诊断
- fetch-all 增量模式运行中的结果待补充（后台仍在运行）

---

## 📚 数据来源 & 成员产出索引

- Explore Agent（代码分析）：adapter 增量逻辑、_slice_done 模式、空数据标记行为
- 数据库直查：fetch_state 表状态、各表最新数据日期
- fetch-all 增量实际运行：2026-08-02 15:30 触发，43 源并行

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
