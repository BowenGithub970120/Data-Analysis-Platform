# 乌拉圭数据源问题确认报告（2026-08-30，实查 + 代码复核）

> 扫描对象：`data/cattle_global/cattle_uruguay.db`（32 张表）对照日期：2026-08-30 本文是**更正版**：初版把"未来空值行"和"两张遗留表停更"误判为数据损坏，复核后结论如下。

## 一、真正的问题：两张「前端依赖 + 后端零采集 + 库内 100% 脏数据」的遗留表

| 表 | 行数 | 库内状态 | 前端依赖 | 后端采集 |
| --- | --- | --- | --- | --- |
| `inac_monthly_slaughter_serie_faena` | 8347 | **100% 脏**：year 列全是报表标题文本（'FAENA DE BOVINOS…'/'Desde Enero 2005'/'Año'）或 `'2005.0'` 这类字符串，**0 行有效整数年份** | `extractSlaughterByAge`（图表 16）读取，期望 novillos/vaquillona/vacas/terneros/toros 5 列 | **无**：不在 `_PANEL_HTTP_TABLES`，仅 `fetch_uruguay` 末尾有个 `get_last_date` 观测调用（try/except 吞掉异常） |
| `inac_monthly_weights_bovinos` | 2982 | **100% 脏**：同上，year 列全是标题文本 / `'1995.0'` 字符串 | `extractMonthlyWeightsBovinos`（图表 41）读取，期望 kg_pie/kg_gancho/rendimiento | **无**：同上 |

**判定**：这是**真 bug**，但性质不是"停更"而是"损坏 + 孤儿"。

- 前端图表 16、41 当前喂的是**脏数据**（extractor 有正则 `^\d{4}$` 兜底，但 `'2005.0'→'2005'` 能过校验，会把 2005 起的错位脏值当真数据画出来）。
- 后端早已不为这两张表写数，只有历史某次错误导入（未跳过表头）留下的垃圾。
- **活跃后继表存在**：
  - 图表 16 的 5 类牛需求 → 可由 `inac_faena_bovinos_mensual`（FAENA_P1，活跃，列 novillos/vacas/terneros/toros/total）满足（粒度从 5 类降为 4 类+合计，Vaquillonas 并入 Vacas）。
  - 图表 41 的体重需求 → 可由 `inac_faena_peso_categoria`（FAENA_P5，活跃，列 categoria/kg_pie/kg_4ta/rendimiento）满足。

## 二、初版误判，已复核更正（非问题 / 监控误报）

### 2.1 「5 张 faena 表含未来空值占位行」—— 误判

复核 2026-08~12 各行后，结论：

- `inac_faena_bovinos_mensual` / `inac_faena_especie` / `inac_faena_peso_categoria` / `inac_faena_peso_especie`：未来月的**当前年列（novillos/total/kg_pie…）为 NULL，但上年对比列（`*_py`）是真实值**（如 2026-09 的 `total_py=178254` = 2025-09 实际值）。→ 这是**合法的同比对比行**，不应删除。删除会丢掉 YoY 数据。
- 仅 `inac_faena_establecimiento_mes` 未来月 `cabezas=0`（该表无 `_py` 列，0 是占位）。
- 新鲜度扫描把 MAX(year,month)=2026-12 判成 `CRIT(future_date)` 是**监控误报**（它把"存在该行"等同于"有数据"）。属扫描逻辑缺陷，非数据损坏。

### 2.2 `inac_exportacion_mercados` 标 CRIT —— 误判

采集配置显式 `"unavailable": True`（`uruguay_adapter.py:839`，getmercados 上游返回空体），fetch 写 skipped 记录。2026-06 起 0 行是**设计如此**，不是漏采。属"已知不可用源"。

## 三、监控盲点（仍成立）

`freshness_scan.py` 的 `CORE_TABLES["uruguay"]` 只监控 5 张核心表，乌拉圭库实际 32 张，多数不在监控内——所以上述问题此前未被巡检发现。建议把"活跃表 + 已知不可用源"纳入监控或显式白名单。

## 四、修复方案（待确认）

**核心修复 = 处理两张 corrupt 遗留表**（图表 16/41 的数据源）。三种策略：

- **A（推荐）重指向活跃表 + 删遗留表**：把 `extractSlaughterByAge` 改读 `inac_faena_bovinos_mensual`、`extractMonthlyWeightsBovinos` 改读 `inac_faena_peso_categoria`；DROP 两张 corrupt 表并从 collector/repo/adapter schema 注销。图表恢复**正确**数据（粒度略降）。
- **B 复活遗留表抓取**：找回上游 xlsx 重写采集函数重抓这两张表（保留 5 类牛/全类别粒度）。风险高——源可能已改版，且需重新验证口径。
- **C 直接删表（图表变空）**：仅 DROP + 注销，前端 2 图表暂时不出数。最快但图表失效。

**次要（可选）监控修复**：修正 `freshness_scan` 对"未来月行 + 当前年 NULL"的误报（计算最新有效月时排除当前年全空行，或对这些表加白名单）。

> 注：INAC 的 Power BI 通道表（precios / exportacion_destino / 周度 faena / 7 张新表）与 INE `ine_ipc` 均正常（最新 2026-07~08），前几轮修复扎实有效，不在本次问题范围内。

## 五、修复执行（2026-08-30，方案 A 已实施）

### 后端（uruguay_collector / \_base_repositories / uruguay_adapter）

- `uruguay_collector.py` TABLES：移除 `inac_monthly_slaughter_serie_faena`、`inac_monthly_weights_bovinos`。
- `_base_repositories.py` 表清单：同步移除两张表。
- `uruguay_adapter.py`：`COLUMN_MAPPINGS` 删除两表列定义；`fetch_uruguay` 末尾 `get_last_date` 观测调用改指 `inac_faena_bovinos_mensual`。
- DB：备份至 `C:\Users\Scarcity\Desktop\inac-db-backups-20260830\cattle_uruguay.db.bak-20260830-1732-before-drop-legacy`，然后 `DROP TABLE` 两张 corrupt 表 + `VACUUM`（8347 + 2982 行脏数据已清除）。
- 诊断脚本 `_scan_uruguay_m3_duplicates.py` 同步移除两表引用。

### 前端（extractors-extended.ts / country.ts）

- `extractSlaughterByAge`（图表 16）→ 改读 `inac_faena_bovinos_mensual`（FAENA_P1，活跃）。粒度从 5 类降为 4 类（Vaquillonas 并入 Vacas，源表无该单列）。
- `extractSlaughterSerieFaena`（图表 40 top10）→ 改读 `inac_faena_establecimiento_mes`（FAENA_P4），字段 `establishment→establecimiento`、`total→cabezas`。
- `extractMonthlyWeightsBovinos`（图表 41）→ 改读 `inac_faena_peso_categoria`（FAENA_P5），字段 `category→categoria`、`live_weight_kg→kg_pie`、`hook_weight_kg→kg_4ta`、`yield_pct→rendimiento`。
- `country.ts` 接口注释同步更新为新源表。

### 验证（全绿）

- 后端 `ruff` 通过；前端 `eslint` 通过；`vitest` 60 项通过；`vue-tsc --noEmit` 通过。
- 列映射已逐一对照生产库真实 schema 校验（novillos/vacas/terneros/toros、establecimiento/cabezas、categoria/kg_pie/kg_4ta/rendimiento 均存在）。
- **未提交 git**（待 review）。
