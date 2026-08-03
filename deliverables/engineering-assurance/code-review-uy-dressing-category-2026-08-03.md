# 乌拉圭出肉率卡片分类数据缺失修正（u3b）

**日期**：2026-08-03 **工作流**：代码修正（工作流 1 衍生） **参与成员**：主理人（Zhen）直接执行；科迪/阿奇/泰莎/雷克斯/多库未独立产出（团队调度工具不可用，与乌拉圭 Tab 专项历史一致）

---

## 📌 TL;DR（执行摘要）

- 整体结论：「出肉率（ 按类别）」卡片（u3b）此前把所有类别（Novillos/Terneros/Vacas/Toros）的出肉率揉成**单条线**，标题写"按类别"却无分类；已对齐相邻 u3a 卡片，改为按 `category` 分组成多条线。
- 数据层无问题：`inac_faena_peso_categoria` 表本身具备 `categoria` 维度，提取器 `extractPesoCategoria` 也正确保留 `category` 字段——根因纯在前端渲染逻辑漏了 `groupBy`。
- 严重度分布：🟠高 1 项（标题与内容不符 / 分类丢失）/ 🟡中 0 项 / 🟢低 0 项
- 阻塞 / 非阻塞：非阻塞，纯前端展示修正。

---

## 🎯 核心结论卡片

| 项目       | 内容                                    |
| ---------- | --------------------------------------- |
| 整体评级   | 🟢 通过                                 |
| 阻塞项数量 | 0                                       |
| 关键行动项 | 2 条（见下方行动清单）                  |
| 建议下一步 | 顺手清理仓库 4 个 pre-existing 类型错误 |

---

## 🔍 修正明细（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 修复动作 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟠高 | 正确性/UX | `use-production-charts.ts:85-91`（u3b） | 卡片标题为"出肉率（ 按类别）"，但 `o` computed 未 `groupBy`，直接 `it.map(...)` 把所有类别 rendimiento 拼成单条 series「出肉率」，导致图表无分类、4 类数据点在同一 date 维度交错重叠 | 改为与 u3a 一致的 `groupBy(it, r=>t(r.category), r=>({date,value:r.yield}))`，生成「Novillos 出肉率 / Terneros 出肉率 / Vacas 出肉率 / Toros 出肉率」4 条线 | 主理人 |

### 改动要点

- 复用同文件已有的 `groupBy` 与 `t()`（翻译 helper），零新增依赖。
- 卡片标题（`t: '出肉率（ 按类别）'`，L82）保持不变——现在数据真正按类别，标题与内容一致。
- 内层 `buildMultiLineChart` 第二参数（图表名）改为 `'出肉率（按类别，%）'`，与卡片标题一致。

### 对比佐证

| 卡片                 | 行               | 分组逻辑                       | 结果      |
| -------------------- | ---------------- | ------------------------------ | --------- |
| u3a 牛屠宰（按重量） | L63-75           | `groupBy` 按 category → 多条线 | ✅ 有分类 |
| u3b 出肉率           | L85-91（修复后） | `groupBy` 按 category → 4 条线 | ✅ 已修正 |

## 🏗️ 架构影响评估

无。纯展示层渲染修正，未触碰数据流、extractor（`extractPesoCategoria` 不变）、fetcher 或后端。

## 🧪 测试覆盖评估

- 该卡片无专属单元测试（`use-production-charts` 无对应 \*.test.ts）。
- 全量类型检查 `pnpm type-check`（vue-tsc --noEmit）通过：**报错列表不含本文件**，本次改动类型安全。
- 仓库现存 4 个 pre-existing 类型错误（非本次范围）：
  - `date-filter.test.ts:254` 测试类型错误
  - `CountryDownstreamSection.vue:458` / `CountryTradeSection.vue:603` / `use-country-downstream-charts.ts:312` — `PriceSeries` 缺 `updateFrequency`
  - 均不在改动文件，建议另立工单。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | u3b 出肉率分类已修正并通过类型检查，前端预览确认乌拉圭 Tab 出肉率卡片显示 4 条分类线 | 前端 | P1 | 已完成 |
| 2 | 顺手修复 `eu3` 死键 bug（`CountryMidstreamSection.vue` 引用 `k:'eu3'` 但全库无定义，Europe Tab 4 张专属卡插不进去） | 前端 | P2 | 待排期 |
| 3 | 清理仓库 4 个 pre-existing 类型错误（Downstream/Trade 段 `updateFrequency` 缺失 + date-filter 测试类型） | 前端 | P3 | 待排期 |

---

## ⚠️ 待完善 / 已知局限

- `t(r.category)` 翻译依赖 `MIDSTREAM_LABELS`，若 `categoria` 取值（如 'Novillos'）无中文映射则原样显示英文类别名；u3a 已采用同一行为，保持一致。
- 乌拉圭 Tab 上游/中游段仍存在其他展示层小问题（见行动清单 2/3），非本次范围。

---

## 📚 数据来源 & 成员产出索引

- 主理人（Zhen）源码级定位与修复：
  - `src/views/market-analysis/cattle-global/composables/use-production-charts.ts`
  - 数据层核查：`extractPesoCategoria`（`extractors-extended.ts:102`，读 `inac_faena_peso_categoria`）、`aggregateCountryData`（`country-aggregator.ts:329`）
- 团队流程说明：本次未走正式 TeamCreate 调度（工具不可用），由主理人直接执行并落盘，符合乌拉圭 Tab 专项历史约定。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
