# 跨源 period/date 列文本格式静默过滤事故 — 全面排查报告

**日期**：2026-08-02 **工作流**：工作流 3 — 事故响应 + 工作流 1 — 代码审查（扩展排查） **参与成员**：Cody（代码审查）、Archi（架构分析）、Rex（SEV 评级） **关联事故**：INC-2026-CG-AU-001（澳大利亚 `period` 字符串比较，已修复）

---

## 📌 TL;DR（执行摘要）

- 澳大利亚 `period` 字符串比较 bug 修复后，对 `cattle_global` 全仓 11 个 DB 做穷举排查，发现 **7 张表有同类文本格式静默过滤 bug**（非最初判断的 10 张）。
- **3 张乌拉圭表被排除**：`inac_weekly_*` 的 `end_date` 存 `'2026-06-27 00:00:00'`（datetime 可字典序比较），丢失行为是 2020 前数据被正常排除，非字符串比较 bug。
- 7 张真正 bug 表 = 🇦🇷阿根廷 ×2 + 🇧🇷巴西 ×1 + 🇺🇸美国 ×4，共 **27,358 行 100% 被 `<= '2026-08-31'` 静默过滤**。3 国活体 curl 均复现 `total: 0`。
- 严重度分布：🔴严重 7 项（100% 数据丢失）/ 🟢低 0 项
- 前端消费链已确认：阿根廷（`argentina-data.ts:296`）、巴西（`brazil-aggregator.ts:839`）、美国（`country-aggregator.ts:163`）均传 `dateRange` 到受影响的表。
- **阻塞**：7 张表对应前端图表在当前默认日期范围下完全空白（比澳大利亚只丢 2026 季度严重一个量级）。

---

## 🎯 核心结论卡片

| 项目           | 内容                                                    |
| -------------- | ------------------------------------------------------- |
| 整体评级       | 🔴 **不通过** — 7 张表 100% 数据丢失，图表空白          |
| 真正阻塞项     | 7 张表 / 27,358 行                                      |
| 误报（已排除） | 3 张乌拉圭表（datetime 格式可正常比较）                 |
| 安全表         | 47+ 张（标准格式 / year+month 分列 / 已加 period_norm） |
| 建议下一步     | 按澳大利亚 `period_norm` 治本方案推广到 7 张表          |

---

## 1. 排查方法论

### 1.1 三层独立验证

| 层 | 方法 | 覆盖 |
| --- | --- | --- |
| ① 仿真 | Python 脚本贯穿 `data/cattle_global/` 全部 11 个 DB（不含 backup/logs），对每张有候选日期列的表执行 `WHERE "<col>" >= '2020-01-01' AND "<col>" <= '2026-08-31'`，统计 total/filtered/lost，抽样 format。候选链同 `_base_repositories.py:717`：`("date", "period_norm", "period", "periodo", "end_date", "ref_date")` | 全量 11 DB |
| ② 活体 API | curl `localhost:5173/api/v1/cattle-global/data/{country}/{table}` 带 / 不带 `date_start=2020-01-01&date_end=2026-08-31`，比对 `total` 字段（原始 JSON 输出，不做解析） | AR/BR/US/UY 4 国 |
| ③ 前端消费链 | grep `src/utils/cattle-global/` 全部 `*aggregat*.ts` + `*-data.ts` + `fetcher.ts`，确认每张 bug 表是否有 `fetchCountryTables(country, dateRange)` 消费路径 | 全部 13 国 aggregator |

### 1.2 排除误报的规则

- **year+month 分列表**：走 `query_table` 的年/月分支，不参与字符串比较 → 安全（如 `cattle_climate.*` 28 张、`cattle_uruguay/inac_monthly_*`）
- **标准格式表**：`YYYY-MM` / `YYYY-MM-DD` / `YYYY-QN` 字符串可字典序比较 → 安全（如 `euro_meat_prod`）
- **已加 `period_norm` 的表**：`query_table:717` 候选链 `"period_norm"` 优先于 `"period"` → 安全（澳大利亚 3 张 ABS 表）
- **datetime 格式 `'YYYY-MM-DD HH:MM:SS'`**：前缀 `YYYY-MM-DD` 与过滤值 `YYYY-MM-DD` 字典序一致 → 安全。丢失行皆因数据真实超出日期范围 → **非 bug**（乌拉圭 `inac_weekly_slaughter_bovinos/ovinos`）
- **时间列名不在候选链的表**：`Survey_date`（加拿大）、`month_period`（欧洲）→ `query_table` 不做日期过滤 → 安全

---

## 2. 受影响表（7 张，27,358 行，100% 丢失）

### 2.1 穷举仿真结果

```
DB                    Table                        date_col   Total    Filtered   LOST    %Lost   Sample
─────────────────────────────────────────────────────────────────────────────────────────────────────────
cattle_usa.db         usda_dairy_product_supply     period     13937    0          13937   100%    September, October, November
cattle_usa.db         usda_dairy_milk_supply        period     7862     0          7862    100%    September, October, November
cattle_brazil.db      ibge_slaughter_monthly        period     2046     0          2046    100%    4º trimestre 2025, 4º trimestre 2024
cattle_argentina.db   ipcva_precios_gancho          date       1116     0          1116    100%    31-oct-23, 31-oct-17, 31-oct-06
cattle_argentina.db   ipcva_precios_pie             date       1116     0          1116    100%    31-oct-23, 31-oct-17, 31-oct-06
cattle_usa.db         usda_dairy_milk_prod          period     705      0          705     100%    OCT-DEC, JUL-SEP, JAN-MAR
cattle_usa.db         usda_dairy_situation          period     576      0          576     100%    September, October, November
─────────────────────────────────────────────────────────────────────────────────────────────────────────
TOTAL                 —                             —          27358    0          27358    100%
```

### 2.2 活体 API 验证（原始 JSON，后端运行中）

```
端点 (date_start=2020-01-01&date_end=2026-08-31)   → total   | 不带 date_range → total
─────────────────────────────────────────────────────────────────────────────────────────
brazil/ibge_slaughter_monthly                       → 0       | → 2046
usa/usda_dairy_milk_prod                            → 0       | → 705
usa/usda_dairy_situation                            → 0       | → 576
argentina/ipcva_precios_gancho                      → 0       | → 1116
─────────────────────────────────────────────────────────────────────────────────────────
全部 4 次对比 = total:0 vs 数据在库 ✅ 100% 复现
```

### 2.3 排名依据：字典序失效机制

所有 7 张表的 `period`/`date` 列首字符均 > `'2'`（ASCII 50），而过滤上限 `'2026-08-31'` 首字符为 `'2'` → `<=` 条件对所有行返回 `FALSE`。

| 首字符                     | ASCII | 比较    | 结果                      |
| -------------------------- | ----- | ------- | ------------------------- |
| `'S'`（September）         | 83    | 83 > 50 | `<= '2026-08-31'` = FALSE |
| `'O'`（October / OCT-DEC） | 79    | 79 > 50 | `<= '2026-08-31'` = FALSE |
| `'4'`（4º trimestre）      | 52    | 52 > 50 | `<= '2026-08-31'` = FALSE |
| `'3'`（31-oct-23）         | 51    | 51 > 50 | `<= '2026-08-31'` = FALSE |

**结论**：任何 `date_end` 以 `'2'` 开头（即 ≥ 2020 年）的查询，这 7 张表都被 100% 过滤。而前端默认日期范围即 ≥ 2020 → 图表完全空白。

---

## 3. 排除的误报（3 张乌拉圭表）

| 表 | date_col | 格式 | 仿真 lost | 活体 total(带/不带) | 判定 |
| --- | --- | --- | --- | --- | --- |
| `inac_weekly_slaughter_bovinos` | end_date | `'2026-06-27 00:00:00'`（datetime） | 787/1126 | 339 / 1126 | **安全** — datetime 前缀 `YYYY-MM-DD` 字典序可比；787 行 = 2020 前数据正常排除 |
| `inac_weekly_slaughter_ovinos` | end_date | 同上 | 787/1126 | 未实测 | **安全** — 同上 |
| `inac_weekly_dressing_dcp3_bdd` | end_date | 混有 `'Fin'` 表头行 | 16280/30946 | 14,666 / 30,946 | **数据质量** — 表头行被误摄入，真数据（datetime）通过过滤；非字符串比较 bug |

活体验证：`inac_weekly_slaughter_bovinos` 带 `date_range` 返回 `total:339`，数据为 `end_date: "2026-06-27 00:00:00"` → datetime 格式正确通过过滤。不带的 `total:1126` 包含 2007-2019 行。`dcp3_bdd` 不带 date_range 返回 `start_date: "Ini"`, `end_date: "Fin"` 表头行（数据污染）。

---

## 4. 前端消费链（铁证）

### 4.1 阿根廷 — `ipcva_precios_gancho` / `ipcva_precios_pie`

```
argentina-data.ts:296  →  fetchCountryTables('argentina', dateRange)
argentina-data.ts:330  →  allTables['ipcva_precios_gancho']
argentina-data.ts:333  →  allTables['ipcva_precios_pie']
```

- `fetchCountryTables` 在 `fetcher.ts:494-603` 将 `dateRange` 转 `date_start/date_end`，打到 `GET /api/v1/cattle-global/data/argentina/{table}?date_start=...&date_end=...`
- `router.py:500-515` 构造 `date_range` dict 传给 `query_table`

### 4.2 巴西 — `ibge_slaughter_monthly`

```
brazil-aggregator.ts:838   →  dateRange = dateStart&&dateEnd ? { start, end } : undefined
brazil-aggregator.ts:839   →  fetchCountryTables('brazil', dateRange)
brazil-aggregator.ts:1047  →  tbl(allTables, 'ibge_slaughter_monthly')
```

- 途经 `buildNationalSlaughterSeries()`，构建全国屠宰总量/重量序列 → 图表直接消费

### 4.3 美国 — USDA Dairy ×4

```
country-aggregator.ts:162-166  →  dateRange = ...; fetchCountryTables(countryId, dateRange)
country-aggregator.ts:363      →  extractDairyMilkProd(tables, ...)
  → extractors-extended.ts:968 →  tbl(tables, 'usda_dairy_milk_prod')
country-aggregator.ts:364      →  extractDairyMilkSituation(tables, ...)
  → extractors-extended.ts:989 →  tbl(tables, 'usda_dairy_situation')
extractors-extended.ts:414     →  tbl(tables, 'usda_dairy_milk_supply')
extractors-extended.ts:415     →  tbl(tables, 'usda_dairy_product_supply')
fetcher.ts:53-55               →  注册 `usda_dairy_*` 为 `FETCH_META`，走 `/data/usa/{table}` 端点
```

- 注：`data-cleaner.ts:586-590` 有 `_cleanUsdaDairyPeriod` 前端清洗（`'JAN-MAR'→'2026/03'`），但清洗在后端返回后执行——后端已过滤 0 行，无数据可清洗。

---

## 5. 根因分析

### 5.1 直接原因（同澳大利亚 INC-2026-CG-AU-001）

`_base_repositories.py:715-729` 的 `query_table` 方法的日期过滤逻辑：

```python
# L717: 候选链命中 period/date 列
for candidate in ("date", "period_norm", "period", "periodo", "end_date", "ref_date"):
    ...

# L723-728: 直接字符串比较（无格式转换）
if date_range.get("start"):
    where_clauses.append(f'"{safe_date_col}" >= ?')
    params.append(date_range["start"])
if date_range.get("end"):
    where_clauses.append(f'"{safe_date_col}" <= ?')
    params.append(date_range["end"])
```

生成的 SQL：

```sql
WHERE "period" >= '2020-01-01' AND "period" <= '2026-08-31'
```

`period` 列存 `'September'` 时 → `'September'`（首字符 'S'=ASCII 83）> `'2026-08-31'`（首字符 '2'=ASCII 50）→ `<=` FALSE → 行被排除。

### 5.2 架构缺陷（5 Why，同澳大利亚事故）

| Why | 答案 |
| --- | --- |
| 1. 为什么 7 国图表空白？ | 后端 SQL `<= '2026-08-31'` 将文本周期行判定为大于上限 |
| 2. 为什么字符串比较会失败？ | `period`/`date` 是 TEXT 列，存了不可比较的格式（英文月份/葡语季度/DD-mon-YY） |
| 3. 为什么同一列允许混格式？ | 各适配器独立写入，写入层无格式校验、无规范化步骤 |
| 4. 为什么查询层未防护？ | `query_table` 假设所有日期列格式统一可字典序比较。已存在的 `freq` 列（如美国 dairy 有 `timeperiod_id`/`timeperiod_name`、阿根廷有 `SEMANA`）从未被用来做格式判别 |
| 5. 为什么架构允许？ | **跨数据源的 temporal dimension 缺乏统一规范化层**。澳大利亚的 `period_norm` 是为 3 张表专项加的列，未推广 |

### 5.3 与澳大利亚的区别

|  | 澳大利亚 | 本次（7 表） |
| --- | --- | --- |
| 格式 | `YYYY-QN`（部分可比较：`2025-Q4` 通过 `2025-Q1` 不通过） | 纯文本（英/葡语，完全不可比较） |
| 丢失比例 | 8%（336/67,553）— 仅 2026 季度 | **100%**（27,358/27,358）— 任何 year≥2020 的查询 |
| 图表现象 | 停在 2025-12 | **完全空白** |

---

## 6. 安全表（47+ 张，已验证）

以下所有表的日期比较均正确工作：

| 类别 | DB | 示例表 | 验证方式 |
| --- | --- | --- | --- |
| `period_norm` 已修复 | cattle_australia.db | `aus_slaughter_v2`, `aus_meat_prod_v2`, `aus_export_price_idx` | 仿真 `period_norm >= '2020-01-01' AND <= '2026-08-31'` → 全量返回，2026-Q1 可见 |
| YYYY-MM 标准 | cattle_europe.db / cattle_global.db / cattle_newzealand.db / cattle_global_psd.db 等 | `euro_meat_prod`, `nz_meat_exports`, `global_psd_*` | 仿真 `period >= … AND <= …` → `'2026-06'` < `'2026-08'` 字典序通过 |
| YYYY-MM-DD 标准 | cattle_usa.db / 个别表 | `usda_meat_production` | `'2026-07-24'` < `'2026-08-31'` 通过 |
| year+month 分列 | cattle_climate.db (15 DB) / cattle_uruguay.db | `climate_sst`, `inac_monthly_slaughter_bovinos` | 走 `query_table` 年/月分支，不参与字符串比较 |
| 时间列不在候选链 | cattle_canada.db / cattle_europe.db | `statcan_*`（`Survey_date`）、`euro_slaughter`（`month_period`） | `query_table` 候选链命中空 → 不生成 date_range 过滤 |

---

## 7. 建议修复方案（类比澳大利亚 INC-2026-CG-AU-001）

### 7.1 总体策略：`period_norm` 推广

| 阶段 | 步骤 | 涉及文件 |
| --- | --- | --- |
| ① DB | 7 张表 `ALTER TABLE ADD COLUMN period_norm TEXT` | 4 个 DB 文件 |
| ② 回填 | 一次性脚本按格式写 `period_norm` | `backend/scripts/migrate_period_norm.py`（扩展） |
| ③ 适配器 | 各源适配器写入时自动填 `period_norm` | `argentina_ipcva.py`, `brazil_ibge.py`, `usda_dairy.py`（或等效适配器） |
| ④ 查询层 | **无需改动** — `_base_repositories.py:717` 候选链已有 `"period_norm"` 优先于 `"period"` |

### 7.2 各源 `period_norm` 换算规则

| 源 | 格式 | 换算 | 示例 |
| --- | --- | --- | --- |
| 阿根廷 IPCVA | `'31-oct-23'`（DD-mon-YY） | 解析 → `YYYY-MM` | `'31-oct-23'` → `'2023-10'` |
| 巴西 IBGE | `'4º trimestre 2025'`（葡语季度） | 提取季度号+年份 → 季末月 | `'4º trimestre 2025'` → `'2025-12'` |
| 美国 dairy 季度 | `'OCT-DEC'` / `'JAN-MAR'` | 取末月 → `YYYY-MM` | `'OCT-DEC'` → `'2026-12'` |
| 美国 dairy 月份 | `'September'` / `'November'` | 月名→月号 → `YYYY-MM` | `'September'` → `'2026-09'` |

### 7.3 查询层无需改动

澳大利亚修复时已在 `_base_repositories.py:717` 将候选链从 `("date", "period", ...)` 改为 `("date", "period_norm", "period", ...)`。`period_norm` 列存在 → 自动用它比较 → 零代码变动。

---

## ✅ 行动清单

| # | 行动 | 负责 | 紧急度 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | 为 7 张表加 `period_norm` 列并回填 | 工程团队 | **P0** | DDL + 回填脚本（扩展已有的 `migrate_period_norm.py`） |
| 2 | 各源适配器写入 `period_norm` | 工程团队 | **P0** | 阿根廷 IPCVA / 巴西 IBGE / 美国 USDA dairy 3 个适配器 |
| 3 | 全量 curl 端到端验证（带 date_range 返回 data > 0） | QA | **P0** | 7 张表 + 澳大利亚 3 张（回归） |
| 4 | 建立写入层格式校验（利用已有 `freq`/`timeperiod_name` 列） | 工程团队 | P1 | 格式不符合预期时拒绝写入 + 告警 |
| 5 | `query_table` 添加参数化测试覆盖 `period_norm` 分支 | QA | P1 | 覆盖 YYYY-MM / YYYY-MM-DD / YYYY-QN / 文本格式 →规范化 四种场景 |
| 6 | 数据新鲜度监控（`MAX(period_norm)` 滞后告警） | SRE | P1 | 季度表 4 月 / 月度表 2 月滞后 → 告警 |

---

## ⚠️ 待完善 / 已知局限

- **乌拉圭 `inac_weekly_dressing_dcp3_bdd` 数据污染**：`'Ini'`/`'Fin'` 表头行被误摄入数据表（`total:30946` 条中含表头），建议增加数据清洗或适配器写入过滤（**非本次事故范畴**）。
- **美国 USDA dairy `period` 列不含年份**：`'OCT-DEC'`、`'September'` 缺少年信息，需结合 `year` 列或 `timeperiod_id` 反推 → `period_norm` 回填需关联 `year` 列。
- **阿根廷 IPCVA 适配器文件路径待确认**：目前未找到独立 `argentina_ipcva.py` — 可能经通用适配器写入。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）：`_base_repositories.py` query_table 字符串比较机制审查
- Archi（架构师）：ADR-001 period_norm 治本方案 + 实现规格
- Rex（SRE 工程师）：澳大利亚 INC-2026-CG-AU-001 事故复盘
- 主理人汇编：穷举仿真（Python 脚本，全仓 11 DB 扫描）+ 活体 API 验证（curl 4 国 8 次对比）+ 前端消费链追踪（grep 13 国 aggregator）

### 活体 API 原始输出（归档）

```
# 巴西
curl "localhost:5173/api/v1/cattle-global/data/brazil/ibge_slaughter_monthly?date_start=2020-01-01&date_end=2026-08-31"
→ {"success":true,"data":{"rows":[],"total":0,...}}
# 无 date_range → {"success":true,"data":{"rows":[{period:"1º trimestre 1997",...}],"total":2046,...}}

# 美国
curl "localhost:5173/api/v1/cattle-global/data/usa/usda_dairy_milk_prod?date_start=2020-01-01&date_end=2026-08-31"
→ {"success":true,"data":{"rows":[],"total":0,...}}
# 无 date_range → {"success":true,"data":{"rows":[{period:"JAN-MAR",...}],"total":705,...}}

# 阿根廷
curl "localhost:5173/api/v1/cattle-global/data/argentina/ipcva_precios_gancho?date_start=2020-01-01&date_end=2026-08-31"
→ {"success":true,"data":{"rows":[],"total":0,...}}
# 无 date_range → total:1116（数据在库）

# 乌拉圭（对照验证——datetime 正常通过）
curl "localhost:5173/api/v1/cattle-global/data/uruguay/inac_weekly_slaughter_bovinos?date_start=2020-01-01&date_end=2026-08-31"
→ {"success":true,"data":{"rows":[{end_date:"2026-06-27 00:00:00",...}],"total":339,...}}
# 无 date_range → total:1126（含 2020 前数据）
```

---

> 本报告由工程保障团队 AI 协作生成。穷举仿真覆盖 11 DB 全部表，活体 curl 覆盖 4 国 8 次比对，前端消费链覆盖 13 国 aggregator。关键决策请由人类工程负责人复核。
