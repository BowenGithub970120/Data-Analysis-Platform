# 乌拉圭 Tab 数据全量覆盖审计

**日期**：2026-07-30 **工作流**：工作流 5（技术债评估 / 数据覆盖审计） **参与成员**：Explore（前端 / 后端 / 聚合层 / 孤儿表核查）

---

## 📌 TL;DR（执行摘要）

- 乌拉圭后端表已从 28 张精简为 23 张；本次清理移除 5 张真正冗余的配置：4 张 INAC 透视表快照 + 1 张死元数据 `inac_precios_meta`
- ⚠️ 更正：原报告将 `inac_weekly_dressing_grafico` 误判为"已被替代的孤儿表"——前端 u8「周度出肉率」图表的历史段（2013–2014）正依赖它，故**保留**其配置（当前不再被重采，为冻结历史快照）
- 其余保留项：`inac_annual_slaughter_tabla_din_mica_1`（前端 u12 在用）、`inac_weekly_slaughter_ovinos`（羊肉，按用户要求保留待后续）
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 0 项 / 🟢低 0 项（纯核查 + 清理，无功能缺陷）

---

## 🎯 核心结论卡片

| 项目       | 内容                                         |
| ---------- | -------------------------------------------- |
| 整体评级   | 🟢 通过                                      |
| 阻塞项数量 | 0                                            |
| 关键行动项 | 2 条                                         |
| 建议下一步 | 羊肉数据后续接入；其余孤儿表择机从采集器移除 |

---

## 一、覆盖总览

| 指标                                    | 数量 |
| --------------------------------------- | ---- |
| 后端总表数（UruguayCollector.\_TABLES） | 28   |
| 前端已使用                              | 21   |
| 孤儿表（后端采集但前端未用）            | 7    |
| 前端多余引用（引用了不存在的表）        | 0    |

## 二、7 张孤儿表分类与判定

### A. 透视表快照（4 张）—— 数据已被基础表完全覆盖

| 孤儿表 | 数据类型 | 前端已用的等价基础表 | 等价性说明 |
| --- | --- | --- | --- |
| `inac_annual_slaughter_tabla_din_mica_2` | 周期数据（年度） | `inac_faena_edad` | `_faena_edad` 含完整的 year×类别×denticion 行数据；`_mica_2` 只是它的透视快照 |
| `inac_monthly_slaughter_tabla_din_mica_1` | 周期数据（月度） | `inac_faena_bovinos_mensual` | 基础表每行 year+month+total，`_mica_1`（行=月×列=年）是同数据透视 |
| `inac_monthly_slaughter_tabla_din_mica_2` | 时点数据（年度聚合） | `inac_faena_establecimiento_mes` | `_establecimiento_mes` 为月度×屠宰场，按年聚合后即 `_mica_2` |
| `inac_monthly_weights_tabla_din_mica` | 周期数据（月度）但仅单筛选快照 | `inac_monthly_weights_bovinos` | `_bovinos` 含所有类别×所有年份；`_mica` 仅 Vaquillona×2025 一组筛选 |

### B. 元数据（1 张）—— 已移除

- `inac_precios_meta`：后端无任何适配器写入逻辑（无 COLUMN_MAPPING，`last_scrape` 字段在后端代码中也不存在）；API 的 `lastFetched` 由独立的 `CrawlCheckpoint` ORM 计算，与此表无关。纯死配置，**已从 `_TABLES` 移除**。

### C. ⚠️ 更正：曾被误判为"已被替代"——前端实际在用（保留）

- `inac_weekly_dressing_grafico`：前端 u8「周度出肉率」图表的**历史段（2013-09 ~ 2014-11 快照）**正依赖它（与 `dcp3_bdd` 的近期数据互补，两者 yield 数值口径不同、不可互换）。当前 `fetch_uruguay` 不再重采此表（冻结历史快照），但前端仍读取，故**保留**其配置，不得删除。

### D. 非牛肉、按用户要求保留（1 张）

- `inac_weekly_slaughter_ovinos`：周度**羊**屠宰。项目当前只展示牛肉，但用户明确要求"羊肉保留，后面会需要"。当前仅有 `data_cleaner.py` 清洗规则，无前端 extractor，待后续接入。

## 三、周期 vs 时点判定（用户提问项）

| 表 | 判定 | 说明 |
| --- | --- | --- |
| `inac_annual_slaughter_tabla_din_mica_2` | 周期数据（年度） | 每年一行，按 Denticion（牙齿/年龄）细分 |
| `inac_monthly_slaughter_tabla_din_mica_1` | 周期数据（月度） | 行=月、列=年 透视，值为全国月度屠宰总量 |
| `inac_monthly_slaughter_tabla_din_mica_2` | 时点数据（年度聚合） | 行=屠宰场、列=年，值为该屠宰场该年总屠宰头数 |
| `inac_monthly_weights_tabla_din_mica` | 周期数据（月度）但仅单筛选快照 | 仅 Vaquillona×2025 的 12 个月体重 |
| `inac_precios_meta` | 元数据（无时间维度） | 爬虫时间戳，非业务数据 |

## 四、关键确认

前端通过更细粒度的基础表（`inac_faena_bovinos_mensual` / `inac_faena_establecimiento_mes` / `inac_monthly_weights_bovinos` / `inac_faena_edad`）直接做聚合与透视，**数据源头与 4 张透视表完全一致（一模一样的数据源）**，不存在重复采集造成的口径差异风险。4 张透视表是 INAC 网站上"交互式动态透视表"的快照，属于结构性冗余采集。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 羊肉（`inac_weekly_slaughter_ovinos`）后续接入前端 extractor —— 数据已在库 + 已有清洗规则，仅需补 extractor | 前端 | P2 | 后续迭代 |
| 2 | ~~4 张透视表 + `inac_precios_meta` + `inac_weekly_dressing_grafico` 从 `_TABLES` 移除~~ **已完成**（2026-07-30）：移除 4 张透视表 + `inac_precios_meta`（grafico 经核查为前端 u8 在用，已保留） | 后端 | ✅ 完成 | 2026-07-30 |

---

## ⚠️ 待完善 / 已知局限

- 羊肉数据目前无前端展示，仅保留在采集层（清洗已完成，无 extractor）
- 更正：原"4 张透视表仍被采集"有误——当前 `fetch_uruguay` 仅爬 EXPO(P1–6)/FAENA(P1–7) 面板，`din_mica` 系列与 `grafico` 均不在爬取循环内（为历史快照）。本次已从 `_TABLES` 与 `COLUMN_MAPPINGS` 清理其死配置；物理 DB 表数据保留（冻结、前端未引用）

---

## 五、清理执行记录（2026-07-30）

### 实际改动

| 文件 | 改动 |
| --- | --- |
| `backend/.../collectors/uruguay_collector.py` | `_TABLES` 由 28 → 23 张，移除 4 张透视表 + `inac_precios_meta` |
| `backend/.../adapters/uruguay_adapter.py` | `COLUMN_MAPPINGS` 移除同样的 4 张透视表死引用；保留 `din_mica_1` 与 `grafico`（前端在用） |

### 移除的表（确认前端零引用、后端无写入逻辑）

- `inac_annual_slaughter_tabla_din_mica_2`
- `inac_monthly_slaughter_tabla_din_mica_1`
- `inac_monthly_slaughter_tabla_din_mica_2`
- `inac_monthly_weights_tabla_din_mica`
- `inac_precios_meta`（纯死配置，无 adapter 写入、API lastFetched 与之无关）

### 保留的表（核查后确认不可删）

- `inac_annual_slaughter_tabla_din_mica_1` — 前端 u12「年度屠宰按省份 pivot」在用（`extractSlaughterByDeptPivot`）
- `inac_weekly_dressing_grafico` — 前端 u8「周度出肉率」历史段（2013–2014）在用（`extractWeeklyDressingGrafico`）
- `inac_weekly_slaughter_ovinos` — 羊肉，按用户要求保留待后续接入

### 验证

- `python -m py_compile` 两个文件均通过
- 后端 `.py` 全量 grep 移除的 5 个表名 → 0 命中（无悬空引用）
- 前端 `src` 全量 grep 移除的 4 张透视表名 → 0 命中（确认前端确实未用）

> 注：物理 DB（`data/cattle_global/cattle_uruguay.db`）中这 5 张表的旧数据未删除（按用户铁律"删除前先备份"，且属非破坏性保留）。如需回收空间，可先备份 DB 后再 `DROP TABLE`。

---

## 📚 数据来源 & 成员产出索引

- Explore（后端）：`UruguayCollector._TABLES` 28 表清单 + `uruguay_adapter.py` 写入逻辑
- Explore（前端）：`extractors-core.ts` / `extractors-extended.ts` 乌拉圭 case 全覆盖核对
- Explore（聚合层）：`country-aggregator.ts` 字段映射
- Explore（孤儿表）：SQLite schema + 样本数据 + 透视表结构判定

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
