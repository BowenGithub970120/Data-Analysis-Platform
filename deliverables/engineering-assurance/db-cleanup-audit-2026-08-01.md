# DB 空表 & 旧数据审计报告

**日期**：2026-08-01 **扫描范围**：19 个 SQLite DB、243 张表、11,995,403 行 **CSV 明细**：`data/cattle_global/_db_scan_20260801.csv`

---

## 📌 TL;DR

- 1 个空表（`mla_saleyard_prices` in `cattle_australia.db`），之前清理时遗留
- 10 张旧数据表（最新数据早于 2025-01-01），其中 4 张 Japan e-Stat 是已知断点
- 5 张孤儿表（DB 中存在但代码无引用），全在 Uruguay INAC
- 3 个冗余文件可安全删除（~8.2 MB）

---

## 🔴 空表

| DB | 表名 | 列 |
| --- | --- | --- |
| `cattle_australia.db` | `mla_saleyard_prices` | id, date, saleyard_id, saleyard_name, category, species, indicator_desc, price_cents_per_kg |

**根因**：之前清理 MLA 冗余表时，`cattle_australia.db` 中的同名表被遗漏（`cattle_mla.db` 中的已删除）。0 行，无数据丢失风险。

**建议**：删除。

---

## 🟠 旧数据表（数据早于 2025-01-01）

| # | DB | 表名 | 行数 | 最新日期 | 根因 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `cattle_japan.db` | `japan_estat_slaughter` | 22,741 | 2017-01-01 | e-Stat 搜索关键词不匹配 | ⚠️ 已知断点 |
| 2 | `cattle_japan.db` | `japan_estat_production` | 22,741 | 2017-01-01 | 同上 | ⚠️ 已知断点 |
| 3 | `cattle_japan.db` | `japan_estat_price` | 13 | 2020-12-01 | 同上 | ⚠️ 已知断点 |
| 4 | `cattle_japan.db` | `japan_estat_inventory` | 964 | 2023-01-01 | 同上 | ⚠️ 已知断点 |
| 5 | `cattle_usa.db` | `fas_gats_beef_trade` | 77 | 2024-01-01 | 多年份请求逻辑已修复，未重跑 | ⚠️ 已知断点 |
| 6 | `cattle_climate.db` | `wb_pink_sheet` | 4,596 | 2024-12-01 | URL 过期已修复，未重跑 | ⚠️ 已知断点 |
| 7 | `cattle_europe.db` | `euro_crop_price` | 36,653 | 2024 (year) | Eurostat 年度数据，2025 未发布 | 🟡 数据源限制 |
| 8 | `cattle_europe.db` | `euro_fatprot` | 2,144 | 2024 (year) | 同上 | 🟡 数据源限制 |
| 9 | `cattle_europe.db` | `euro_milk_price` | 11,590 | 2024 (year) | 同上 | 🟡 数据源限制 |
| 10 | `cattle_comtrade.db` | `comtrade_trade_by_partner` | 8,626 | 2024 (year) | UN Comtrade API 限制 | 🟡 数据源限制 |

**分类**：

- 已知断点（代码已修复但未重跑）：#1-6
- 数据源限制（API 尚未发布 2025/2026 数据）：#7-10

---

## 🟡 孤儿表（DB 中存在但代码无引用）

| #   | DB                  | 表名                                      | 行数 |
| --- | ------------------- | ----------------------------------------- | ---- |
| 1   | `cattle_uruguay.db` | `inac_annual_slaughter_tabla_din_mica_2`  | 50   |
| 2   | `cattle_uruguay.db` | `inac_monthly_slaughter_tabla_din_mica_1` | 18   |
| 3   | `cattle_uruguay.db` | `inac_monthly_slaughter_tabla_din_mica_2` | 52   |
| 4   | `cattle_uruguay.db` | `inac_monthly_weights_tabla_din_mica`     | 19   |
| 5   | `cattle_uruguay.db` | `inac_precios_meta`                       | 1    |

全部来自 Uruguay INAC 采集器，表名含 `tabla_din_mica`（西语"动态表"），很可能是 INAC 网页爬虫解析 HTML 表格时自动生成的临时表。`inac_precios_meta` 仅 1 行，可能是元数据表。

**建议**：确认 `uruguay_inac.py` 适配器是否仍在使用这些表。若废弃，可删除（共 140 行，无实质数据量）。

---

## 🟢 冗余文件

| 文件                                                        | 大小   | 说明             |
| ----------------------------------------------------------- | ------ | ---------------- |
| `database/data/cattle_argentina.db`                         | 0 MB   | 空文件，无任何表 |
| `data/cattle_global/cattle_comtrade.db.bak_20260731_213936` | 4.1 MB | 旧备份           |
| `data/cattle_global/cattle_comtrade.db.bak_20260731_213957` | 4.1 MB | 旧备份           |

**建议**：全部删除（~8.2 MB）。

---

## 📊 各 DB 概览

| DB                     | 表数    | 总行数         | 空表  | 旧数据 |
| ---------------------- | ------- | -------------- | ----- | ------ |
| cattle_argentina.db    | 27      | 485,303        | 0     | 0      |
| cattle_australia.db    | 14      | 73,950         | 1     | 0      |
| cattle_brazil.db       | 16      | 259,867        | 0     | 0      |
| cattle_canada.db       | 13      | 78,513         | 0     | 0      |
| cattle_climate.db      | 39      | 414,452        | 0     | 1      |
| cattle_comtrade.db     | 3       | 19,225         | 0     | 1      |
| cattle_europe.db       | 20      | 1,214,709      | 0     | 3      |
| cattle_fao.db          | 6       | 76,095         | 0     | 0      |
| cattle_global.db       | 3       | 721            | 0     | 0      |
| cattle_japan.db        | 8       | 46,687         | 0     | 4      |
| cattle_korea.db        | 3       | 202            | 0     | 0      |
| cattle_mexico.db       | 3       | 200            | 0     | 0      |
| cattle_mla.db          | 17      | 8,423,328      | 0     | 0      |
| cattle_new_zealand.db  | 4       | 20,106         | 0     | 0      |
| cattle_paraguay.db     | 3       | 200            | 0     | 0      |
| cattle_south_africa.db | 3       | 202            | 0     | 0      |
| cattle_uk.db           | 4       | 134,895        | 0     | 0      |
| cattle_uruguay.db      | 29      | 84,259         | 0     | 0      |
| cattle_usa.db          | 60      | 662,489        | 0     | 1      |
| **合计**               | **275** | **11,995,403** | **1** | **10** |

注：275 是包含 `_fetch_state`、`crawl_checkpoint` 等内部管理表的总数；排除下划线开头表后是 243 张业务表。

---

## ✅ 行动清单

| # | 行动 | 紧急度 | 说明 |
| --- | --- | --- | --- |
| 1 | 删除 `cattle_australia.db/mla_saleyard_prices` 空表 | P1 | 清理遗留，0 行无风险 |
| 2 | 重跑已修复的采集器（Japan e-Stat / FAS GATS / WB Pink Sheet） | P1 | 6 个已知断点，代码已修 |
| 3 | 删除 3 个冗余文件（~8.2 MB） | P2 | 空 DB + 2 个旧备份 |
| 4 | 确认 Uruguay INAC 5 张孤儿表是否需要保留 | P2 | 共 140 行，疑似临时表 |
| 5 | Eurostat 3 表等待 2025 年度数据发布后重跑 | P3 | 数据源限制，非代码问题 |

---

> 本报告由自动化 DB 扫描生成，CSV 明细见 `data/cattle_global/_db_scan_20260801.csv`。
