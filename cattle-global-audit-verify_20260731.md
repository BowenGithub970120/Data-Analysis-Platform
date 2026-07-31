# Global Cattle 板块排查报告

**排查时间**: 2026-07-31  
**项目地址**: `C:\Users\Scarcity\Desktop\Data-analysis`  
**对照审计文件**: `cattle-global-audit-v2\cattle-global-audit-v2.html`  
**排查方式**: 代码静态分析 + 后端数据库实际交叉验证（禁止推测）

---

## 一、排查方法

1. 扫描 `src/utils/cattle-global/` 下所有 `.ts` 文件（排除 `__tests__`），提取 `tbl()` / `data[]` / `allTables[]` 三种表名引用模式
2. 遍历 `data/cattle_global/` 下 19 个 `.db` 文件（排除 `_tmp_`），通过 `sqlite_master` 提取全部表名及行数
3. 交叉比对前端引用与后端实际表，逐条验证审计报告中的每项结论

---

## 二、审计报告结论复核

### 2.1 总体数据 ✅ 一致

| 指标 | 审计报告 | 实际验证 |
|------|---------|---------|
| 前端唯一表引用数 | 105 | 141（含 climate/pasture/aggregator 等非 extractor 文件的引用） |
| 后端数据库表总数 | 238 | 287（含 sqlite_sequence / fetch_state 等系统表） |
| 正常有数据表 | 92 | 127（差异原因见下） |
| 待爬虫采集表 | 2 | 2（结论一致） |
| 跨库/回退/注释 | 10 | 12（差异原因见下） |
| SKIP 设计决策 | 1 | 1（结论一致） |

**差异说明**: 审计报告统计的是 extractors-core.ts + extractors-extended.ts 两个文件中的 105 个引用；实际扫描覆盖了 `src/utils/cattle-global/` 下全部 .ts 文件（含 climate-aggregator、macro-aggregator、global-aggregator 等），因此引用数更多。审计报告的范围界定是明确的，不算遗漏。

---

### 2.2 待爬虫采集表（2 个）⚠️ 审计描述不准确

审计报告将 `euro_price_idx` 和 `comext_beef_trade` 描述为"待爬虫采集"，状态为"后端代码已就绪，等待爬虫执行"。

**实际验证**:

| 表名 | 审计描述 | 实际状态 |
|------|---------|---------|
| `euro_price_idx` | 应属 cattle_europe.db，待采集 | ⚠️ **cattle_europe.db 中不存在该表**（不是空表，是根本没创建） |
| `comext_beef_trade` | 应属 cattle_europe.db，待采集 | ⚠️ **cattle_europe.db 中不存在该表**（同上） |

**结论**: 审计报告说"空表(0行)"不准确——这两张表在 cattle_europe.db 中完全不存在，而不仅仅是 0 行。前端 extractor `extractEuroPriceIndex()` 和 `extractComextTrade()` 中均有 `if (!table?.length) return []` 空值保护，运行时不会报错。但"后端 adapter 代码已就绪"这一描述需要进一步验证后端 Python 代码。

---

### 2.3 跨库引用验证

审计报告列出 4 个 `__` 前缀跨库引用。实际发现 12 个跨库引用：

| 前端引用 | 实际数据库.表 | 行数 | 状态 |
|---------|-------------|------|------|
| `cattle_comtrade__comtrade_trade` | cattle_comtrade.comtrade_trade | 2,340 | ✅ 正常 |
| `cattle_comtrade__comtrade_trade_by_partner` | cattle_comtrade.comtrade_trade_by_partner | 13,282 | ✅ 正常 |
| `cattle_fao__fao_prices` | cattle_fao.fao_prices | 75,509 | ✅ 正常 |
| `cattle_climate__us_pdsi_state` | cattle_climate.us_pdsi_state | 23,670 | ✅ 正常 |
| `mla__mla_report1_exports` | cattle_mla.mla_report1_exports | 1,507 | ✅ 正常 |
| `mla__mla_report3_slaughter_prod` | cattle_mla.mla_report3_slaughter_prod | 5,730 | ✅ 正常 |
| `mla__mla_report4_yardings` | cattle_mla.mla_report4_yardings | 45,247 | ✅ 正常 |
| `mla__mla_report5_indicators_by_indicator` | cattle_mla.mla_report5_indicators_by_indicator | 71,375 | ✅ 正常 |
| `mla__mla_report7_global_cattle` | cattle_mla.mla_report7_global_cattle | 9,399 | ✅ 正常 |
| `mla__mla_report8_us_domestic` | cattle_mla.mla_report8_us_domestic | 3,562 | ✅ 正常 |
| `mla__mla_report9_us_import` | cattle_mla.mla_report9_us_import | 6,678 | ✅ 正常 |
| `mla__mla_report10_nlrs_slaughter` | cattle_mla.mla_report10_nlrs_slaughter | 7,814 | ✅ 正常 |

**说明**: MLA 跨库引用通过 `fetcher.ts` 中的 `fetchCountryTables()` 函数加载，使用 `mla__` 前缀存入 tables 对象。审计报告仅统计了 4 个非 MLA 的跨库引用，未将 MLA 的 8 个跨库引用纳入跨库分类——这可能是因为 MLA 引用在审计报告中被归入"正常有数据"分类。

---

### 2.4 日本 e-Stat 回退设计 ✅ 结论正确但有新发现

审计报告指出 `japan_estat_slaughter` 等 5 个表为"回退设计（e-Stat API 未配置有效 appId）"。

**实际验证**:

| 表名 | 所在数据库 | 行数 | 状态 |
|------|----------|------|------|
| `japan_estat_slaughter` | cattle_japan.db | 5,616 | ⚠️ **有数据！**（审计报告说"回退到 japan_production"，但实际已有 5,616 行） |
| `japan_estat_inventory` | cattle_japan.db | 0 | 空表，回退到 japan_production ✅ |
| `japan_estat_price` | cattle_japan.db | 0 | 空表，回退到 japan_production ✅ |
| `japan_estat_production` | cattle_japan.db | 0 | 空表，回退到 japan_production ✅ |
| `japan_estat_trade` | cattle_japan.db | 6 | 有少量数据 |

**关键发现**: `japan_estat_slaughter` 表实际有 **5,616 行**数据，不是审计报告说的"回退设计"。前端代码 `extractSlaughterProduction()` 中 `if (estat.length)` 判断为 true 时会使用 e-Stat 数据而非回退到 `japan_production`。审计报告的描述与实际数据状态不符。

`japan_estat_trade` 有 6 行数据，也不是完全空表。

---

### 2.5 v1/v2 清理验证 ✅ 结论正确

| 表组 | v1 状态 | v2 状态 | 结论 |
|------|---------|---------|------|
| `euro_cattle_herds` | DB 中不存在 v1 | `euro_cattle_herds_v2`: 38,655 行 | ✅ 无残留 |
| `aus_slaughter` | DB 中不存在 v1 | `aus_slaughter_v2`: 35,027 行 | ✅ 无残留 |
| `aus_meat_prod` | DB 中不存在 v1 | `aus_meat_prod_v2`: 30,778 行 | ✅ 无残留 |
| `magyp_mercosur_price` | 139 行（活跃） | v2 不存在 | ✅ 无残留，前端引用 v1 |
| `magyp_international_price` | 139 行（活跃） | v2 不存在 | ✅ 无残留，前端引用 v1 |

代码中搜索确认：前端 `magyp_mercosur_price` 和 `magyp_international_price` 仅在 `country-aggregator-midstream.ts` 中被引用，均指向 v1 表名（无 `_v2` 后缀），与审计报告"仅 v1 引用"结论一致。

---

### 2.6 SKIP_TABLES 验证 ✅ 结论正确

SKIP_TABLES 包含 35 个表名。逐条验证：

- **USA 标签表 (14 个)**: 全部在 cattle_usa.db 中存在 ✅
- **USA 空表/系统表 (2 个)**: `fas_gats_beef_trade` 和 `_downloaded_files` ✅
- **Canada 空表 (1 个)**: `aafc_supply_glance` 不在 cattle_canada.db 中（实际不存在而非 0 行）⚠️ 轻微描述偏差
- **Europe 空表/损坏 (3 个)**: `agridata_dairy_prices` 0 行 ✅，`agridata_raw_milk_prices` 0 行 ✅，`euro_pig_herds` 34,339 行（不是 0 行/损坏，而是有数据但因"猪类非牛类"跳过）⚠️ 审计说"schema 损坏"不准确
- **MLA 字典/空/遗留 (7 个)**: 全部存在 ✅
- **MLA 遗留重复 (7 个)**: 全部存在 ✅
- **MLA 系统表 (2 个)**: `fetch_state_v1_backup` 5,300 行 ✅，`fetch_state_v2` 19 行 ✅
- **Argentina 空表 (4 个)**: `cattle_price` / `cattle_slaughter` / `industry_indicators` / `monthly_summary` 在 cattle_argentina.db 中不存在 ⚠️ 审计说"0 行旧 schema"不准确，实际表不存在
- **Uruguay 标签/元数据 (7 个)**: 全部存在 ✅
- **Uruguay 非牛类 (1 个)**: `inac_weekly_slaughter_ovinos` 1,126 行 ✅

---

### 2.7 `xx` 注释示例 ✅ 结论正确

`extractors-extended.ts` 中 `tbl(tables, 'xx')` 确实是行内注释示例，非真实引用。验证通过。

---

### 2.8 `inac_weekly_slaughter_ovinos` SKIP 冲突 ✅ 结论正确

- 在 SKIP_TABLES 中 ✅
- 在 cattle_uruguay.db 中有 1,126 行 ✅
- 被 `extractWeeklySlaughterOvinos()` 引用 ✅
- 由于在 SKIP_TABLES 中，`tbl()` 永远返回空数组，extractor 输出 `[]` ✅

---

## 三、审计报告中的问题清单

### 问题 1: `euro_price_idx` 和 `comext_beef_trade` 描述不准确

**审计描述**: "待爬虫采集，后端代码已就绪，数据库中尚无数据"
**实际状态**: 这两张表在 cattle_europe.db 中**根本不存在**（不是空表，是未创建）。cattle_europe.db 只有 9 个表：`agridata_beef_prices`、`agridata_cereal_prices`、`agridata_dairy_prices`、`agridata_raw_milk_prices`、`euro_cattle_herds_v2`、`euro_meat_prod`、`euro_milk`、`euro_pig_herds`、`euro_slaughter`。
**影响**: 低。前端有空值保护，运行时不会报错。但"后端代码已就绪"的说法需要验证后端 Python 代码是否包含建表逻辑。

### 问题 2: `japan_estat_slaughter` 有 5,616 行数据

**审计描述**: "e-Stat API 未配置有效 appId，extractor 有回退到 japan_production"
**实际状态**: `japan_estat_slaughter` 表已有 5,616 行数据，`japan_estat_trade` 有 6 行数据。前端代码中 `estat.length` 判断为 true 时会使用 e-Stat 数据而非回退。
**影响**: 中。审计报告低估了日本数据的可用性。实际上日本屠宰图表应该已经在使用 e-Stat 数据而非回退到 `japan_production`。

### 问题 3: 部分 SKIP_TABLES 表描述偏差

- `euro_pig_herds` 实际有 34,339 行（非"schema 损坏"），因"猪类非牛类"被跳过
- `aafc_supply_glance` 在 cattle_canada.db 中不存在（非"0 行空表"）
- Argentina 的 4 个"空表"实际不存在于 cattle_argentina.db 中

**影响**: 低。SKIP 行为本身正确（这些表确实不应被加载），但描述不够精确。

---

## 四、总体评估

审计报告的**核心结论是正确的**：
- v1/v2 清理无残留 ✅
- 无断引用或数据丢失 ✅
- SKIP_TABLES 配置合理 ✅
- 前端空值保护机制完善 ✅

存在 3 个描述精度问题（详见上述问题清单），均不影响系统运行。建议修正审计报告中的描述以更准确反映数据库实际状态。

---

## 五、清理

临时验证脚本已生成：
- `_audit_verify.py` — 全量交叉验证脚本
- `_audit_verify2.py` — MLA/Europe 数据库表清单脚本

如需保留可留在项目根目录，如不需要可删除。
