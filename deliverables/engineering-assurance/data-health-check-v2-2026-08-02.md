# 端到端数据健康检查报告 v2

**日期**：2026-08-02
**工作流**：事故响应（数据健康检查 + SEV 评级 + 代码审查）
**参与成员**：Cody（代码审查师）、Rex（SRE 工程师）

---

## 📌 TL;DR（执行摘要）

- **整体结论**：之前的健康检查存在大量误报（NASS/meat_stats 等），经代码级验证后确认真正的问题只有 3 个，其中 ABS `_slice_done()` 永久跳过 bug 为 Critical 级别。
- 严重度分布：🔴严重 1 项（ABS bug）/ 🟠高 1 项（Eurostat full_refresh bug）/ 🟡中 3 项（Japan R7 stat IDs 缺失、AMS LMR 滞后待诊断、监控体系缺失）/ 🟢低 1 项（代码重复）
- 阻塞：ABS bug 为阻塞项，会随时间推移永久丢失新数据；其余为有条件修复项。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过 |
| 阻塞项数量 | 1（ABS `_slice_done()` bug） |
| 关键行动项 | 4 条（P0×1 + P1×2 + P2×1） |
| 建议下一步 | 本周修复 ABS bug（< 5 行代码），本月完成 AMS LMR 诊断和 Japan R7 stat IDs 补充 |
| 修复总工时 | 9-16 小时 |

---

## 📊 数据全貌（所有 19 个数据库最新状态）

### 🟢 确认健康（数据到 2026 年，非代码问题）

| DB | 关键表 | 行数 | 最新数据 | 数据源 |
|----|--------|------|---------|--------|
| cattle_usa | nass_cattle_data | 423K | 2026 | NASS QuickStats API |
| cattle_usa | nass_cattle_inventory | — | 2000-2026 | NASS（从 2000 开始，非 bug） |
| cattle_usa | usda_meat_stats | 73K | 1917-2026 | USDA ERS（非停在 2004） |
| cattle_usa | us_drought_monitor | — | 2026-07-28 | USDM |
| cattle_usa | cftc_cot | — | 2026-07-28 | CFTC |
| cattle_usa | fas_gats_beef_trade | 148 | 2025-01 | USDA FAS GATS（API 源滞后） |
| cattle_brazil | cepea_price | — | 2026-07 | CEPEA |
| cattle_brazil | secex_trade | 199K | 2018-2026 | SECEX |
| cattle_argentina | mag_entry | — | 2026-08-01 | MAG |
| cattle_canada | statcan_inventory | — | 2026 | StatCan |
| cattle_canada | federal_slaughter | — | 2026-07 | StatCan |
| cattle_uk | slaughterings | — | 2026-12（预测） | Defra |
| cattle_uk | deadweight | — | 2026-07-04 | AHDB |
| cattle_climate | pasture_weather | — | 2026-08-01 | Open-Meteo |
| cattle_global | wb_pink_sheet | 4,704 | 2026-06 | World Bank（已修复） |
| cattle_global | wasde | — | 2026-12（预测） | USDA WASDE |
| cattle_comtrade | comtrade_* | — | 2025 | UN Comtrade（已知滞后） |

### 🟡 确认滞后（API 源未发布更新，非代码问题）

| DB | 关键表 | 最新数据 | 原因 |
|----|--------|---------|------|
| cattle_japan | japan_estat_inventory | 2025-01 | 适配器 bug 已修复（2026-08-02），R7 汇总数据到 2025-01 |
| cattle_japan | japan_estat_production | 2024-01 | MAFF 尚未发布 R7 数据 |
| cattle_japan | japan_estat_slaughter | 2024-01 | MAFF 尚未发布 R7 数据 |
| cattle_australia | aus_slaughter_v2 | 2026-Q1 | ⚠️ 可能是 ABS `_slice_done()` bug 导致 |
| cattle_australia | aus_meat_prod_v2 | — | ⚠️ 可能是 ABS `_slice_done()` bug 导致 |
| cattle_usa | ams_lmr_price | 2025-12 | 待诊断：USDA 未发布 或 slug_id 变更 |
| cattle_europe | eurostat_* | 2024-2025 | Eurostat 发布周期 + full_refresh bug |

### 🔴 空表（适配器尚未完成首次抓取）

| DB | 空表 |
|----|------|
| cattle_argentina | cattle_price, cattle_slaughter, monthly_summary（3 张） |
| cattle_australia | MLA indicators, saleyard_prices 等（4 张） |

---

## 🔍 确认问题（按 SEV 评级排序）

### 🔴 SEV-2：ABS `_slice_done()` 永久跳过 bug

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/australia_abs.py`
**行号**：48, 77-80, 93-101, 140-142, 153-158

**根因**：
1. `_slice_done()`（第 77 行）检查 `fetch_state.completed=1` 后直接 `continue` 跳过
2. `full_refresh` 参数被接受但**完全未使用**（第 48 行），无法绕过此检查
3. 失败路径也标记 `completed=1`（第 95/100/142 行），形成"0 行中毒"
4. `_mark_slice()` 的 `ON CONFLICT DO UPDATE SET completed=1` 一旦写入永不复位

**影响**：一旦首次抓取完成，ABS 发布 2026-Q2/Q3 新数据后不会重新拉取，`aus_slaughter_v2` 和 `aus_meat_prod_v2` 永久停留在首次抓取状态。

**修复方案**（< 5 行代码）：

```python
# 第 69 行 conn.commit() 之后添加：
if full_refresh:
    conn.execute("DELETE FROM fetch_state WHERE source=?", (SOURCE,))
    for _, tname, _ in CATTLE_FLOWS:
        conn.execute(f'DELETE FROM "{tname}"')
    conn.commit()

# 第 77 行修改：
if not full_refresh and _slice_done(conn, SOURCE, df_id, "v1"):
    ...

# 第 93-101 行（API 失败不标记 completed）：
if data is None:
    logger.warning("abs %s: all versions failed", df_id)
    continue  # 移除 _mark_slice 调用

# 第 140-142 行（异常不标记 completed）：
except Exception as e:
    logger.exception("abs %s failed: %s", df_id, e)
    # 移除 _mark_slice 调用
```

---

### 🟠 SEV-2：Eurostat `full_refresh` 逻辑顺序 bug

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/eurostat_agri.py`
**行号**：171-177

**根因**：`full_refresh` 的 DELETE 清除语句（第 177 行）在 `_slice_done()` 检查（第 171 行）之后。一旦某数据集标记为 `completed=1`，`_slice_done()` 返回 True → `continue` 跳过，永远到不了 DELETE。

**影响**：`full_refresh=True` 对已标记 completed 的数据集无效。

**修复方案**：将 DELETE 移到 `_slice_done()` 检查之前。

---

### 🟡 SEV-3：Japan e-Stat R7 slaughter/production stat IDs 缺失

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/japan_estat.py`

**根因**：`_ESTAT_STATS_IDS` 中 R7 仅有 inventory 类别（0004047181），缺少 slaughter 和 production。

**影响**：如果 MAFF 已发布 R7 屠宰/生产数据，则完全抓不到。但 MAFF 通常有 6-12 个月发布滞后，可能尚未发布。

**行动**：
1. 用 e-Stat `getStatsList` API 搜索 R7 屠宰/生产统计表
2. 如已发布 → 立即添加 stat IDs（升级为 P0）
3. 如未发布 → 添加 TODO 注释 + 季度检查提醒

---

### 🟡 SEV-3（倾向 SEV-2）：AMS LMR 停在 2025-12

**文件**：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/ams_lmr_adapter.py`

**根因**：不确定。代码层面已正确适配 USDA 的 slug_id 迁移（从 `LM_CTxxx` 到数字 ID），可能是 USDA 确实未发新报告，也可能是 slug_id 再次变更。

**行动**：
1. 手动调用 `https://mpr.datamart.ams.usda.gov/services/v1.1/reports/2466?allSections=true&lastReports=30` 验证
2. 如 slug_id 变更 → 更新 `LMR_REPORTS` 列表（升级为 P0）
3. 如 USDA 确实未发布 → 添加监控告警

---

### 🟢 低：三处 `_slice_done()` 代码重复

`_slice_done`/`_mark_slice` 在 `australia_abs.py`、`eurostat_agri.py`、`comtrade_adapter.py` 中完全相同的实现复制了三次。建议提取到 `incremental_utils.py` 共享模块。

---

## 📋 之前误报澄清

| 之前误报 | 实际情况 | 验证方式 |
|----------|---------|---------|
| NASS cattle_data 停在 2021 | ❌ 错。1960-2026，423K 行 | 代码级验证 |
| nass_cattle_inventory 停在 2000 | ❌ 错。NASS API 的 inventory 数据就是从 2000 年开始的 | 代码级验证 |
| USDA meat_stats 停在 2004 | ❌ 错。1917-2026，73K 行 | 代码级验证 |

---

## 📈 监控告警建议（数据新鲜度 SLA）

| 数据源 | 期望更新频率 | SLA 阈值 | 告警级别 |
|--------|-------------|---------|---------|
| ABS | 季度 | 最近数据点 > 120 天 | WARNING → CRITICAL |
| AMS LMR | 日/周 | 最近 report_date > 14 天 | WARNING |
| AMS LMR | 日/周 | 最近 report_date > 30 天 | CRITICAL |
| Japan e-Stat | 年度 | 最近数据年份 < 当前年份-1 | WARNING |
| Comtrade | 年度 | 最近数据年份 < 当前年份-1 | INFO（已知滞后） |
| FAS GATS | 月 | 最近数据点 > 90 天 | WARNING |

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | 修复 ABS `_slice_done()` bug（见上方修复方案） | 后端开发 | P0 | 本周 |
| 2 | 诊断 AMS LMR 数据滞后根因：调用 USDA API 确认 slug_id 有效性 | 后端开发 | P1 | 本月 |
| 3 | 搜索 e-Stat API 确认 R7 屠宰/生产 stat IDs 是否已发布 | 后端开发 | P1 | 本月 |
| 4 | 实现数据新鲜度 SLA 监控（health_check.py 定时任务） | 后端开发 | P2 | 下个迭代 |
| 5 | 修复 Eurostat `full_refresh` 逻辑顺序 bug | 后端开发 | P2 | 下个迭代 |
| 6 | 将 `_slice_done`/`_mark_slice` 提取到 `incremental_utils.py`（消除代码重复） | 后端开发 | P2 | 下个迭代 |

---

## ⚠️ 待完善 / 已知局限

- AMS LMR slug_id 是否再次变更需实测 USDA API 确认（本次未做 API 调用）
- Japan e-Stat R7 stat IDs 是否已发布需搜索 e-Stat API 确认
- ABS bug 修复后需运行一次 `full_refresh=True` 回填可能缺失的 2026-Q2 数据
- 监控告警方案仅为建议，需确认告警通道（日志/钉钉/webhook）
- Comtrade/Korea/Mexico/Paraguay/South Africa 等滞后属于 UN/FAO 数据源特性，非代码问题

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）：`australia_abs.py`、`eurostat_agri.py`、`comtrade_adapter.py` 三文件全面代码审查，发现 4 个严重/高优先级问题 + 6 项改进建议
- Rex（SRE 工程师）：SEV 分级（SEV-2 ×2 + SEV-3 ×2）、行动优先级排序（P0×1 + P1×2 + P2×3）、监控 SLA 建议、工时估算 9-16h
- 数据库扫描：Python 3.10 全量扫描 19 个 `cattle_*.db`，逐表检查行数和最新日期

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
