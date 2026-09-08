# 全球牛肉模块 · 墨西哥/巴拉圭/日本/韩国 数据可更新性审计

> 审计日期：2026-09-08 范围：端到端（爬虫控制台源定义 → 采集器/落库表 → DB 实际状态 → 前端读取字段）结论先行：**日本问题最多（3 个字段结构性永久为空 + 生产/屠宰/价格时间序列冻结）；墨西哥/巴拉圭屠宰为 FAOSTAT 占位、无法从真实国家源更新；韩国韩牛系列空表且设计性跳过永不更新。出口/进口（UN Comtrade 投影）四国均可正常更新。**

---

## 一、端到端总览（按国家）

### 日本 (japan) — 问题最多

**源治理**：`japan_estat`（e-Stat / MAFF API，状态 ACTIVE），采集器 `JapanEstatCollector` 近期真实重跑过（DB `inserted_at` = 2026-07-31 / 2026-08-01 / 2026-08-25）。

**落库表（cattle_japan.db）实测**：

| 表 | 关键字段 | 行数 | 最新日期 | 状态 |
| --- | --- | --- | --- | --- |
| japan_estat_inventory | head_count | 1046 | 2025-01 | ✅ 真实可用 |
| japan_estat_price | price_jpy_per_kg | 369 | 2024-12 | ✅ 真实可用 |
| japan_estat_trade | quantity_kg, value_usd | 204 | 2025-01 | ✅ 真实（Comtrade） |
| japan_estat_production | production_kg | 22874 | 2024-01 | ❌ production_kg **22874/22874 全空** |
| japan_estat_slaughter | carcass_weight_kg | 22874 | 2024-01 | ❌ carcass_weight_kg **22874/22874 全空** |

**结构性空字段（非 bug，上游就不提供）**：

- `production_kg`：adapter 显式置 NULL（`japan_estat.py:1179` / `:1303`「源文件无官方生产量，production_kg 置 NULL」）。e-Stat 牛统计表只给 `head_count`，**无产量字段**。
- `carcass_weight_kg`：slaughter 的 INSERT 只写 `head_count`，从不写该列（`japan_estat.py:1292-1298`），故恒为 NULL。
- `price_jpy_per_head`：price 的 INSERT 只写 `price_jpy_per_kg`（`japan_estat.py:1216` / `:1258`），该列 369/369 全空。

**时间序列冻结**：production / slaughter 停在 **2024-01**，price 停在 **2024-12**。原因：对应 e-Stat 表为「令和6年（2024）」版本，上游 MAFF 尚未发布 2025 版（inventory 有「令和7年（2025）」表故到 2025-01）。重跑采集器无法突破上游未发布。

**前端塌陷（src/utils/cattle-global/japan-estat-extractor.ts）**：

- `extractEstatProduction` 读 `production_kg`→全 0；回退 `japan_production`（MAFF 表）的 `carcass_weight_kg`——但 **cattle_japan.db 中根本没有 `japan_production` 表**，回退也失效 → **日本「生产」图完全空白**。
- `extractEstatSlaughter` 的 production 读 `carcass_weight_kg`→全 0；回退同样缺失 → **屠宰「产量/胴体重」图空白**（仅 head_count 有数据，但前端用 carcass_weight_kg 反推 production）。
- 价格 / 存栏 / 贸易三图正常。

---

### 巴拉圭 (paraguay)

**源治理**：`paraguay`（ACTIVE），但 `source_catalog.py:124-128` 明确标注 `paraguay_slaughter` 为**占位/种子数据，待 SENACSA 真实抓取（非真实源）**；仅 `paraguay_exports` 来自 UN Comtrade 真实投影。

**落库表（cattle_paraguay.db）**：

- `paraguay_exports` ✅ 451 行，至 2025-01，UN Comtrade 真实 → 可更新。
- `paraguay_slaughter` ⚠️ 100 行，至 2026-04，含 `head_count`+`carcass_weight_kg`（前端渲染正常）——但 `source` 为 FAOSTAT/种子，真实巴拉圭源 **SENACSA 未接入**，无法按真实国家源刷新。

**结论**：出口数据可更新；屠宰数据为 FAOSTAT 占位，**无法从真实源更新**（重跑采集器也不会变，因为对应的 paraguay collector 实际不喂这张表）。

---

### 墨西哥 (mexico)

**源治理**：`mexico`（ACTIVE），`source_catalog.py:96-100` 标注 `mexico_slaughter` 为**占位/种子，待 SIAP/SENASICA**（非真实源）；`mexico_exports` 来自 Comtrade。

**落库表（cattle_mexico.db）**：

- `mexico_exports` ✅ 69 行，至 2025-01，Comtrade 真实 → 可更新。
- `mexico_slaughter` ⚠️ 96 行，至 2025-12，`source='FAOSTAT'`，含 `head_count`+`carcass_weight_kg`（前端渲染正常）——但非墨西哥官方源。

**结论**：出口可更新；屠宰占位，无法从真实源更新。

---

### 韩国 (korea)

**源治理**：`korea`（**SKIPPED**）——`source_catalog.py:107-112`：用户 2026-08-27 决策**主动跳过 KOSIS/KREI 接入，不臆造数据**。

**落库表（cattle_korea.db）**：

- `korea_imports` ✅ 105 行，至 2025-01，UN Comtrade 投影（由 comtrade 写入，`inserted_at=2026-09-02`）→ 可更新。
- `korea_hanwoo` ❌ **0 行空表**——韩牛本地生产/价格系列完全无数据；因源 SKIPPED，永不补数。

**结论**：进口可更新；韩牛系列空白且**设计性永久空**（非缺陷，是跳过决策的结果）。

---

## 二、汇总矩阵

| 国家 | 真实可用（可更新） | 占位/冻结（无法从真实源更新） | 结构性空字段 | 时间序列冻结点 |
| --- | --- | --- | --- | --- |
| 日本 | inventory / price / trade | — | production_kg、carcass_weight_kg、price_jpy_per_head | prod/slaughter=2024-01，price=2024-12 |
| 巴拉圭 | exports | slaughter（FAOSTAT 占位） | — | — |
| 墨西哥 | exports | slaughter（FAOSTAT 占位） | — | — |
| 韩国 | imports | — | korea_hanwoo（空表，SKIPPED） | — |

---

## 三、根因与建议

1. **日本 production / carcass_weight / price_per_head 三字段**：e-Stat 官方牛统计表本身不含这些量，是**上游结构性缺字段**，重跑采集器无法解决。建议：
   - 前端对生产/胴体重图做「无官方产量数据」标注或隐藏；
   - 若需产量，应换含胴体重/产肉量的其他 MAFF 数据源（不同统计表或 API），而非用 head_count×系数派生（已被红线禁止）；
   - 2025 版 production/slaughter/price 时间序列等待 e-Stat 发布后自然补齐。

2. **墨西哥/巴拉圭 slaughter**：当前为 FAOSTAT 年度/占位数据，真实国家源（SIAP/SENASICA、SENACSA）未接入。建议二选一：① 接入真实国家源替换占位；② 在前端明确标注「屠宰=FAOSTAT 估算，非官方实时」。

3. **韩国 korea_hanwoo**：设计性跳过导致永久空。建议：要么接入 KOSIS/KREI，要么前端隐藏韩牛系列（避免空白图误导）。

> 备注：四国 **出口/进口（UN Comtrade 投影）均真实且可更新**，是这条链路里唯一端到端健康的部分。
