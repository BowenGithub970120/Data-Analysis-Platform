# 阿根廷 Mercosur/国际价格表修复报告

**日期**：2026-07-30 **工作流**：数据源修复（方案 A：恢复声明 + 保留历史数据） **参与成员**：Cody（代码审查师/实施）、Rex（SRE 数据扫描）、主理人（编排+根因溯源）

---

## 📌 TL;DR（执行摘要）

- **结论**：`magyp_mercosur_price` 与 `magyp_international_price` 两张对比表已恢复声明，前端零改动即可重新展示 2015–2025 的历史趋势。
- **根因反转**：此前误判为"获取不到"而移除——实际数据来自 MAGyP 独立对比文件 `Precios_Mercosur_MENSUAL.xlsx` / `Precios_internacionales_MENSUAL.xlsx`，该文件现已 404 删除；主工作簿（仍存活）**不含**这些对比列，故数据无法重新获取。
- **严重度分布**：🔴严重 0 / 🟠高 0 / 🟡中 0 / 🟢低 0（修复已完成，仅历史数据冻结）
- **数据状态**：两张表各 132 行，最新 = 2025-12，**冻结保留**（源失效，无法实时更新）

---

## 🎯 核心结论卡片

| 项目       | 内容                                              |
| ---------- | ------------------------------------------------- |
| 整体评级   | 🟡 历史数据已恢复展示，但实时更新不可行（源已删） |
| 阻塞项数量 | 0（前端展示已恢复）                               |
| 关键行动项 | 2 条（normalized 隐患已消除；方案 B 已确认不做）  |
| 建议下一步 | 无需进一步动作；历史数据冻结展示已满足需求        |

---

## 🔍 根因溯源（关键反转）

### 第一次误判链

1. 数据新鲜度审计中，Cody 发现这两表"URL 为空、adapter 跳过" → 判定为"获取不到"
2. 主理人据此将两表从 `_TABLES` 移除（误删），以为在清理废弃数据源
3. 用户确认"需要修复" → 重新调查

### 真相（curl + git 历史 + 主工作簿实测三重验证）

- **git 历史**（`eca8138d` 最早版本）显示两表曾配置真实 URL：
  - `magyp_mercosur_price` → `https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Precios_Mercosur_MENSUAL.xlsx`
  - `magyp_international_price` → `https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Precios_internacionales_MENSUAL.xlsx`
- **curl 实测**：上述两个 URL 均 **404**，且所有 MAGyP 新路径变体、搜索引擎均找不到替代地址
- **主工作簿实测**：活跃源共用的 `Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx` 仍 **HTTP 200 存活**（103 KB），但全表搜索 `Brasil/Uruguay/Paraguay/Canadá/Australia/Argentina/Mercosur` 均为 **0 命中**——它只含阿根廷**国内**指标，从不包含这两张对比表
- **结论**：两张对比表是**独立文件**的产物，该文件已被 MAGyP 官网改版删除，**数据确实无法重新获取**

### 数据内容（DB 实测）

| 表 | 行数 | 范围 | 对比维度 |
| --- | --- | --- | --- |
| `magyp_mercosur_price` | 132 | 2015-01 ~ 2025-12 | 阿根廷 + 巴西 SP/MT/MS + 乌拉圭 + 巴拉圭（USD/kg 量级） |
| `magyp_international_price` | 132 | 2015-01 ~ 2025-12 | 美国 Choice 公牛/阉牛 + 加拿大 + 澳大利亚 |

> 注：`Canadá`、`Australia (2)` 近期列值为 NULL（源缺失），必须保留 NULL 而非补 0。

---

## 🔧 修复实施（方案 A）

### 改动文件清单（2 个，Cody 实施）

**1. `backend/src/apps/crawler/cattle_global/infrastructure/collectors/argentina_collector.py`**

- `_TABLES`（L38-39）在 `"magyp_monthly_summary"` 之后加回两项：`"magyp_mercosur_price"`、`"magyp_international_price"`
- NOTE 注释更新为："Restored to \_TABLES on 2026-07-30 — source file 404/deleted, data frozen at 2025-12, preserved for frontend display"

**2. `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_magyp.py`**

- `DATA_SOURCES`（L63-72）追加两个条目，`"url": ""`：
  - `mercosur_price` → `magyp_mercosur_price`
  - `international_price` → `magyp_international_price`
- 空 URL 命中 L139-141 的 `if not url: continue`，**优雅跳过**，不触发 404 重试 / 错误日志

### 前端消费链路（零改动即可恢复）

- `src/utils/cattle-global/fetcher.ts` → `fetchCountryTables('argentina')` **动态枚举**源 DB 全部表名，两表存在即自动返回
- `src/utils/cattle-global/argentina-data.ts:311-315` → 硬编码读取 `allTables['magyp_mercosur_price']` / `['magyp_international_price']`，按 `period` 透视填充 `mercosurPriceData` / `intlPriceData`
- 图表组件 `use-argentina-live-cattle-charts.ts:339` 已接线消费

---

## ✅ 验证结果（Cody + 主理人双重确认）

| 验证项 | 结果 |
| --- | --- |
| grep 命中（collector L38-39） | ✅ 两表名已加回 `_TABLES` |
| grep 命中（adapter L63-72） | ✅ 两 DATA_SOURCES 条目已加回 |
| DB 历史数据 | ✅ `magyp_mercosur_price` 132 行 / max 2025-12；`magyp_international_price` 132 行 / max 2025-12，原始列无缺失 |
| 语法检查（ast.parse） | ✅ 两文件 SYNTAX OK |
| 清洗安全性（in-memory 跑 `clean_arg_magyp_columns`） | ✅ 原始列零丢失、NULL 保留、行数不变；最坏情况（"清洗破坏历史"）未发生 |
| 前端展示 | ✅ 零改动，重新填充即自动展示 |

### 清洗副作用（已永久消除，2026-07-30）

- 已从 `data_cleaner.py` 的 `CLEANING_RULES`（原 L699-700）移除 `("argentina", "magyp_mercosur_price", clean_arg_magyp_columns)` 与 `("argentina", "magyp_international_price", clean_arg_magyp_columns)` 两条注册，替换为一节 NOTE 注释（现 L699-703）说明冻结原因
- 验证（Cody，in-memory）：对两表调用 `apply_cleaning` 返回行不再含任何 `normalized_` 键，原始列与 `Canadá=None` 完整保留，行数不变；未注册表名走 pass-through 直接返回原行
- 前端读**原始列**，展示不受影响；重复图例隐患已根除

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 方案 A 已落地：两表声明恢复、历史数据保留、前端自动展示 | Cody / 主理人 | ✅ 完成 | 2026-07-30 |
| 2 | ✅ normalized\_\* 重复序列隐患已消除：从 `data_cleaner.py` 的 `CLEANING_RULES` 移除两表的清洗注册，使其透传；前端不会生成重复图例 | Cody | ✅ 完成 | 2026-07-30 |
| 3 | ⛔ 方案 B（替代源重建）按用户指示**不做** —— 数据源已结构性失效，口径对齐成本高；历史数据冻结展示已满足需求 | 主理人 | ⛔ 不做 | 2026-07-30 |

---

## ⚠️ 待完善 / 已知局限

- **实时更新不可行**：MAGyP 对比文件已 404 删除且无替代地址，两表数据永久冻结于 2025-12（结构性限制，只能接受）
- **方案 B 不实施**：用户已明确"方案 B：不做"——数据源结构性失效、口径对齐成本高、历史冻结展示已满足需求，故不重建替代源
- **唯一残余限制**：未来若想恢复实时更新，需先找到可用的替代公开数据源并新建合成表；当前不纳入 backlog

---

## 📚 数据来源 & 成员产出索引

- **Rex（SRE）原始产出**：268 张表最新日期扫描，`magyp_*` 两表标记为"2025-12 滞后"（非年度数据，是月度）
- **Cody（代码审查师）原始产出**：
  - 第一轮误判报告（"URL 为空、获取不到"）
  - 现状分析报告（确认两表是主工作簿对比列抽取产物——此假设后被主工作簿实测证伪）
  - 方案 A 实施报告（2 文件改动 + 验证）
- **主理人根因溯源**：git 历史找回原始 URL + curl 实测 404 + 主工作簿实测确认不含对比列

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
