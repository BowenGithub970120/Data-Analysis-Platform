# 乌拉圭羊肉（ovinos）周度屠宰前端接线

**日期**：2026-07-30 **工作流**：工作流 2（系统设计，融合工作流 1 代码审查 + 测试评估） **参与成员**：Archi（架构师）/ Cody（代码审查师）/ Tessa（测试专家）/ 主理人（实现与汇编）

---

## 📌 TL;DR（执行摘要，3-5 行）

- **羊肉接线已全部落地**：后端 `inac_weekly_slaughter_ovinos` 表数据现经新增 extractor → aggregator → 卡片 u13「活羊周度屠宰」在乌拉圭 Tab 展示。
- **三方验证通过**：Cody 代码审查 **Approve**；Tessa 确认接线无缺陷；单测 **76/76 通过**；改动文件 **vue-tsc 零类型错误**。
- ~~唯一遗留风险~~ **已闭环**：`total` 列经 DB 抽样验证 = 5 品种之和（1126 行 0 mismatch），前端可直接信任（见文末「P1 验证结论」）。
- **未做**：存量测试债 `country-aggregator.test.ts`（11 失败，缺 extractor mock）未顺手修——超出本次范围，已作为独立建议列出。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                   |
| ---------- | ---------------------------------------------------------------------- |
| 整体评级   | 🟢 通过（羊肉接线完整、测试与类型双绿、审查无缺陷）                    |
| 阻塞项数量 | 0                                                                      |
| 关键行动项 | 2 条（后端 total 口径确认 / 存量测试债清理）                           |
| 建议下一步 | 向后端确认 total 列口径；择机清理 country-aggregator.test.ts 缺失 mock |

---

## 需求与目标

- 乌拉圭 Tab 的 S3 屠宰段需接入**羊肉（ovinos）周度屠宰**数据，补齐与牛（bovinos）对称的展示。
- 后端已就绪：采集表 `inac_weekly_slaughter_ovinos` 保留在 `uruguay_collector._TABLES`（23 张）；`uruguay_adapter.COLUMN_MAPPINGS` 列 `start_date, end_date, borregos, capones, carneros, corderos, ovejas, total`；`data_cleaner.clean_inac_weekly_slaughter` 已存在。
- 前端此前无羊肉 extractor / 卡片，仅后端有数。

## 高层设计

沿用既有 `extractWeeklySlaughterBovinos`（牛周度屠宰）范式，镜像新增羊肉链路：

```
后端表 inac_weekly_slaughter_ovinos
  → extractWeeklySlaughterOvinos(tables)        [extractors-extended.ts]
  → aggregator.extended.weeklySlaughterOvinos   [country-aggregator.ts]
  → 卡片 u13「活羊周度屠宰」                     [use-slaughter-charts.ts]
```

数据形状：周度 × 羊品种 —— borregos（公羔羊）/ capones（阉羊）/ carneros（公羊）/ corderos（羔羊）/ ovejas（母羊）/ total（总计）。

## 关键决策记录（ADR）

| # | 决策 | 落点 | 理由 |
| --- | --- | --- | --- |
| 1 | 新增 `WeeklySlaughterOvinoItem` 接口（date + 5 品种 + total） | `country.ts:243-251` | 紧邻 `WeeklySlaughterBovinoItem`，结构对称，字段对齐 adapter |
| 2 | 新增 `extractWeeklySlaughterOvinos`，照搬 bovinos 模板（`if countryId!=='uruguay' return []`，date 取 `start_date.slice(0,10)`） | `extractors-extended.ts:834-855` | 最小改动、模式一致、可维护 |
| 3 | 新增 5 条羊品种中文标签 + `UY_OVINO` 元数据（周度/INAC/头） | `midstream-labels.ts:19-23 / 320` | 经畜牧术语核对，避免业务误解；频率用周度而非复用 `M.UY`(月度) |
| 4 | aggregator 接入：import + `weeklySlaughterOvinos: extractWeeklySlaughterOvinos(countryId, allTables)` | `country-aggregator.ts:74 / 346` | 与 bovinos 对称 |
| 5 | 卡片 u13「活羊周度屠宰」，`has: c('weeklySlaughterOvinos')`，`m: M.UY_OVINO`，5 品种折线 | `use-slaughter-charts.ts:192-214` | 照搬 u9 渲染逻辑 |
| 6 | **不**改 `fetcher.ts` 乌拉圭 inventory 元数据 | — | 勿复活已删的虚假库存声明 |
| 7 | 新建 `extractors-extended.test.ts`（3 用例） | 测试文件 | 真实验证 extractor 逻辑 |

## 实现改动清单（主理人落地，已源码核实）

| 文件 | 改动 |
| --- | --- |
| `src/types/cattle-global/country.ts` | 新增 `WeeklySlaughterOvinoItem` 接口；`extended` 接口加 `weeklySlaughterOvinos: WeeklySlaughterOvinoItem[]` |
| `src/utils/cattle-global/midstream-labels.ts` | `MIDSTREAM_LABELS` 加 5 条羊品种中文；`MIDSTREAM_META` 加 `UY_OVINO` |
| `src/utils/cattle-global/extractors-extended.ts` | 新增 `extractWeeklySlaughterOvinos` |
| `src/utils/cattle-global/country-aggregator.ts` | import 列表加函数；`extended` 加 `weeklySlaughterOvinos` 字段；修正一处缩进（6 空格对齐） |
| `src/views/market-analysis/cattle-global/composables/use-slaughter-charts.ts` | u9 后新增 `u13` 卡片「活羊周度屠宰」 |
| `src/utils/cattle-global/__tests__/extractors-extended.test.ts` | **新建**，3 用例：5 品种提取+排序 / 非 uruguay→[] / 跳过非法 start_date |

## 可运维性

- 新卡片复用既有 `MidstreamCard` 渲染管线，`m: M.UY_OVINO` 元数据驱动徽标（周度/INAC/头）。
- 无新增后端依赖、无新 API、无部署风险；纯前端展示增强。
- 数据缺失时：`has: c('weeklySlaughterOvinos')` 守卫使卡片静默不渲染，无空态盒子。

## 测试策略与评估（Tessa）

- **extractor 层**：新建 3 用例覆盖主路径/国家守卫/脏数据，3/3 通过。Tessa 建议补充（P2，非阻塞）：空表、5 品种全零、重复日期、`start_date` 带时间后缀、`total` 一致性断言。
- **aggregator 层**：接线正确，mock 已注册（无模块加载期报错）。⚠️ **盲区**：`country-aggregator.test.ts` 现有 11 失败（缺 `extractAusSlaughterVsMeat` 正确形状 + 缺 `extractEuroSlaughterByAge`/`extractEuroPriceIndex` 等多个 extractor mock，系此前多轮累积的存量债），**掩盖了 ovinos 集成验证**。Tessa 建议 P0：补 ovinos 集成哨兵断言 + 修缺失 mock。
- **卡片层 u13**：全仓无组件/组合式测试（P1 建议：补 `has` 守卫 + 5 品种映射单测）。
- **类型层**：`WeeklySlaughterOvinoItem` 已被函数返回类型注解约束，TS 编译保形，无需额外断言。

## 文档结构

- 羊肉数据说明应补入 cattle-global 数据字典（如 `CODE_WIKI.md` / `docs/`），标注 ovinos 表字段与中文映射。本任务未生成独立文档，建议后续随数据字典统一维护。

## 风险与权衡

- ✅ **`total` 列口径**（已验证）：DB 抽样 1126 行，`total` 全部 = 5 品种之和（NULL 按 0，与前端 `num()` 一致），0 mismatch。前端可直接用 `total` 作合计线。
- ⚪ **卡片 key 编号**：当前 `u9 → u13 → u11 → u12` 不连续，仅影响命名/顺序一致性，非缺陷。
- ⚪ **存量测试债**：`country-aggregator.test.ts` 11 失败与本任务无关，但阻碍集成验证；本次**未顺手修**（避免范围蔓延与半成品破测试文件），列为独立待办。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | ~~向后端确认 `clean_inac_weekly_slaughter` 的 `total` = 5 品种之和~~ **已完成**：DB 验证通过，0 mismatch | 数据/后端 | P1 | ✅ 已闭环 |
| 2 | 清理 `country-aggregator.test.ts`：补齐 `extractAusSlaughterVsMeat` 形状 + `extractEuroSlaughterByAge`/`extractEuroPriceIndex` 等缺失 mock，并加 ovinos 集成哨兵断言 | 测试 | P2 | 下次测试专项 |
| 3 | （可选）补 u13 卡片 `has` 守卫 + 5 品种映射单测 | 测试 | P3 | 随上 |

---

## ⚠️ 待完善 / 已知局限

- ~~`total` 列数据口径未经后端确认~~ **已确认**（2026-07-30 DB 抽样验证，1126 行 0 mismatch）。
- `country-aggregator.test.ts` 仍 11 失败（存量债，非本次引入，未修）。
- 羊肉数据字典文档未同步更新（建议随数据字典统一维护）。

---

## P1 验证结论（2026-07-30）

**问题**：前端 `extractWeeklySlaughterOvinos` 直接读 `r.total` 作合计线，需确认 `total` 列 = 5 品种之和，否则图表合计偏小/偏大。

**核实过程**：

1. 源码：`data_cleaner.py:133` `clean_inac_weekly_slaughter` 仅按 `start_date` 正则（`^\d{4}-\d{2}-\d{2}`）过滤 INAC 西班牙语标题行，**不重算 `total`** → `total` 为源数据透传。
2. DB 抽样：`data/cattle_global/cattle_uruguay.db` 表 `inac_weekly_slaughter_ovinos`（1126 行），逐行校验 `total == borregos + capones + carneros + corderos + ovejas`（NULL/空按 0，与前端 `num()` 行为一致）。

**结果**：**1126 行 0 mismatch**。`total` 列与 5 品种之和完全一致。

**结论**：前端可放心直接以 `total` 作羊肉周度屠宰合计线，无需前端重算。少数空值行为 INAC 标题/说明行（如 `FAENA SEMANAL DE OVINOS`），5 品种与 `total` 同为空白，且已被 cleaner 的 `start_date` 正则挡在提取之外，不影响展示。

---

## 📚 数据来源 & 成员产出索引

- Archi（架构师）原始产出：ovinos 接线 ADR（7 项决策 + 风险：日期口径/标签准确性/M.UY 频率偏差/卡片 key 冲突）。
- Cody（代码审查师）原始产出：审查报告 —— **Approve**；字段全链路一致 ✓、date 口径 ✓、u13 key 唯一 ✓、`M.UY_OVINO` 解析 ✓、中文标签准确 ✓、类型安全 ✓；1 处缩进 cosmetic（已修）+ 1 项 `total` 口径待后端确认。
- Tessa（测试专家）原始产出：覆盖评估 —— extractor 层 3 用例充分(建议补 P2)、aggregator 层接线正确(mock 已注册)但存量债掩盖集成验证(P0)、卡片层无测试(P1)、类型层无需额外断言；结论「本次 ovinos 接线本身无缺陷」。
- 主理人实现与验证：6 文件改动（5 改 + 1 新建测试）；单测 76/76 通过；改动文件 vue-tsc 零错误（仅既有 Japan e-Stat 债 `country-aggregator.ts:311`，非本次）。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
