# USA Tab 后端字段 → 前端图表覆盖度审计

**日期**：2026-07-30 **工作流**：综合代码审查 + 测试评估（字段覆盖审计） **参与成员**：Cody（代码审查师）、Tessa（测试专家）、Explore 团队（前端 + 后端探索）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：USA Tab 的 35-40 个图表已覆盖绝大多数后端字段，9 个疑似未使用的字段中 **7 个实际通过 composables 间接消费**，仅 **2 个真正未被使用**（`usaPdsi` 和 `nassCattleInventory`）。
- 严重度分布：🔴严重 2 项 / 🟠高 3 项 / 🟡中 2 项 / 🟢低 2 项
- 阻塞 / 非阻塞：非阻塞，但建议尽快清理 2 个真正冗余字段以减少每次 USA Tab 加载的无效数据传输。
- 关键修正：初步探索报告将 `cattleFeeding`、`heifersHerd`、`feederSupply`、`dairyMilkProd`、`dairySituation`、`usaSlaughterByYear`、`grainFutures` 误判为"未使用"，经 Tessa 深入 grep 验证，这些字段均有实际消费路径。

---

## 🎯 核心结论卡片

| 项目       | 内容                                               |
| ---------- | -------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（2 个字段可安全清理）                |
| 阻塞项数量 | 0                                                  |
| 关键行动项 | 4 条                                               |
| 建议下一步 | 移除 `usaPdsi` 和 `nassCattleInventory` 的数据拉取 |

---

## 🔍 审查发现（按严重度排序）

### 🔴 严重

| # | 严重度 | 类别 | 位置 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| CR-1 | 🔴严重 | 性能 | `country-aggregator.ts:314` → `extractUsaPdsi` | **`extended.usaPdsi` 数据被拉取但前端零引用**。Palmer 干旱严重程度指数按 50 州 × 多年份返回（预估 ~1000 行），每次 USA Tab 加载白白传输。`PastureDashboard` 使用的 PDSI 数据来自独立路径 `PastureData.pdsiState`（`climate.ts`），与此字段完全无关。 | 从 `country-aggregator.ts` USA 分支移除 `extractUsaPdsi()` 调用和对应 import；保留类型定义但标注 `@deprecated`。 | Cody / Tessa |
| CR-2 | 🔴严重 | 正确性 | `usa-extended-aggregator.ts:152-181` + `country.ts:735` | **`nassCattleInventory` 已拉取但前端零引用**。`UsdaInventorySection` 实际使用 `data.overview.inventory` 和 `data.midstream.inventoryByCategory`，而非此字段。每次 USA Tab 加载额外执行 NASS 牛只存栏 API 调用并返回数据，但从未渲染。 | 确认产品无近期使用计划后，从 `usa-extended-aggregator.ts` 移除查询逻辑（约 15 行），从 `country.ts` 移除 `USAExtendedData.nassCattleInventory` 类型定义。 | Cody / Tessa |

### 🟠 高

| # | 严重度 | 类别 | 位置 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| CR-3 | 🟠高 | 可维护性 | `country-aggregator.ts` + `extractors-extended.ts` | **`extended` 字段的消费路径不透明**。7 个字段（cattleFeeding、heifersHerd 等）通过 composables（`use-production-charts.ts`、`use-inventory-charts.ts` 等）间接消费，但 aggregator 中没有任何注释或注解表明消费关系，导致初次探索时误判为"未使用"。 | 在 `country.ts` 类型定义中为每个 `extended.*` 字段添加 `@consumer` JSDoc 注解，标注消费该字段的 composable/组件。 | Cody |
| CR-4 | 🟠高 | 测试债 | `usa-extended-aggregator.ts`（273 行） | **USA Tab 核心数据聚合器零测试覆盖**。包含 13 个 API 调用、`Promise.allSettled` 错误处理、数据转换逻辑，全部没有对应的测试文件。 | 至少补充 `extractDataArray` 工具函数边界测试 + 各 API 的 `Promise.allSettled` 错误处理测试 + `droughtMonitor` 累积值转换逻辑测试。 | Tessa |
| CR-5 | 🟠高 | 可维护性 | `extractors-extended.ts`（35 个 extractor 函数） | **extractor 层零测试覆盖**。35 个 extractor 函数直接操作数据库查询结果 → 前端类型转换，任何数据格式变更都可能导致运行时错误而无法在 CI 中捕获。 | 为关键 extractor（至少涵盖所有被 USA Tab 消费的函数）补充单元测试。 | Tessa |

### 🟡 中

| # | 严重度 | 类别 | 位置 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| CR-6 | 🟡中 | 可维护性 | `usa-extended-aggregator.ts` + `country-aggregator.ts` | **`grainFutures` 类型定义存在但聚合器未赋值，属于"幽灵字段"**。`USAEextendedData` 接口声明了该字段，但 `usa-extended-aggregator.ts` 没有对应的查询逻辑，运行时始终为 `undefined`。 | 检查前端是否引用 `grainFutures`（Tessa 确认：GrainFuturesSection 在 Climate tab 中，使用独立 API 而非 USA aggregator）。若 USA Tab 确认无引用，从 `USAEextendedData` 类型中移除。 | Cody |
| CR-7 | 🟡中 | 性能/测试 | 全项目 | **缺乏"字段覆盖度"自动化检测**。目前依赖人工探索来发现后端拉取但前端未使用的字段，效率低且不可持续。 | 创建 `scripts/field-coverage-check.ts` 脚本：解析 aggregator 的字段 key → grep 前端确认消费 → 输出未使用字段报告。加入 CI pipeline。 | Tessa |

### 🟢 低

| # | 严重度 | 类别 | 位置 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| CR-8 | 🟢低 | 可维护性 | `country.ts` 类型定义 | **TypeScript 类型系统承诺了比实际消费更多的字段**。IDE 自动补全会列出所有 `extended.*` 字段，新开发者可能误选未维护的字段。 | 考虑引入"按 Tab 裁剪类型"模式：`USAEextendedDataUsed` 仅包含实际消费的字段。 | Cody |
| CR-9 | 🟢低 | 文档 | 全项目 | **无字段消费文档**。后端 API 返回的字段与前端图表之间的映射关系没有文档记录，只能通过 grep 代码推断。 | 在 `country.ts` 中建立 `@consumer` 注解规范，形成活文档。 | Cody |

---

## 🏗️ 架构影响评估

本次审计的核心发现是：**USA Tab 的数据聚合架构（country-aggregator + usa-extended-aggregator）本身设计合理，问题在于"贪心拉取"策略**——聚合器在编写时假设"前端可能用到"而拉取了全部 USDA 表数据，但实际仅有部分字段被消费。

**修正后的字段状态分类**：

```
✅ 已消费（约 28 个字段）— 通过直接绑定或 composables 间接消费
  ├── beef: production, imports, exports, domestic_consumption, beginning_stocks, ending_stocks
  ├── cattle: animal_numbers, slaughter_total, ending_stocks, ...（PSD 活牛 13 字段）
  ├── extended: foragePricePpi/USD, meatStats, wholesalePrices, dairyAnnual, dairySupply, stateMeatProd
  ├── extended: cattleFeeding → use-production-charts.ts（育肥成本多线图）
  ├── extended: heifersHerd → use-inventory-charts.ts（母牛存栏演变）
  ├── extended: feederSupply → use-production-charts.ts（育肥牛供给）
  ├── extended: dairyMilkProd → use-production-charts.ts（奶业生产）
  ├── extended: dairySituation → use-production-charts.ts（奶业状况）
  ├── extended: usaSlaughterByYear → use-slaughter-charts.ts（屠宰按年堆叠柱）
  ├── usaExtended: drought → DroughtMonitorChart
  ├── usaExtended: nassCropProgress, feedlotCost, ersFeedGrains
  ├── usaExtended: feederCattleMkt, cftcCot, ersLivestockOutlook
  ├── usaExtended: amsLmrCattlePrices, amsLmrBoxedBeef
  ├── usaExtended: boxedBeefCutout, coldStorage
  └── usaExtended: marketDepth.weeklySlaughter, marketDepth.feedlotCost

⚠️ 待清理（2 个字段）— 零前端引用
  ├── extended.usaPdsi → PastureDashboard 使用独立 PDSI 路径（climate.ts）
  └── usaExtended.nassCattleInventory → UsdaInventorySection 使用 overview.inventory

❓ 幽灵字段（1 个字段）— 类型定义但未赋值
  └── usaExtended.grainFutures → GrainFuturesSection 在 Climate tab 中使用独立 API
```

---

## 🧪 测试覆盖评估

### 当前测试状态

| 模块 | 测试文件 | 覆盖情况 |
| --- | --- | --- |
| `country-aggregator.ts` | `country-aggregator.test.ts` | ✅ 10 个测试用例，但全部使用 mock（不验证 extractor 逻辑） |
| `usa-extended-aggregator.ts` | — | ❌ 零覆盖（273 行） |
| `extractors-extended.ts` | — | ❌ 零覆盖（35 个 extractor 函数） |
| Composables（`use-production-charts.ts` 等） | — | ❌ 零覆盖 |
| `usaPdsi` extractor | — | ❌ 移除后无测试需更新 |
| `nassCattleInventory` API 调用 | — | ❌ 移除后无测试需更新 |

### 清理操作对测试的影响

**移除 `usaPdsi` 和 `nassCattleInventory` 对现有测试零影响**，因为这两个字段的相关代码路径完全没有任何测试覆盖。这既是好消息（清理无阻力），也是坏消息（测试债严重）。

### 建议补充的测试

1. `usa-extended-aggregator.ts`：`extractDataArray` 边界测试 + `Promise.allSettled` 错误处理 + `droughtMonitor` 转换逻辑
2. `extractors-extended.ts`：至少覆盖 USA Tab 实际消费的 extractor 函数
3. Composables：快照测试确保数据 → ECharts option 映射正确

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 从 `country-aggregator.ts` 移除 `extractUsaPdsi()` 调用和 import | 前端开发 | P0 | 本周 |
| 2 | 从 `usa-extended-aggregator.ts` 移除 `nassCattleInventory` 查询逻辑（约 15 行），从 `country.ts` 移除类型定义 | 前端开发 | P0 | 本周（需先确认产品无使用计划） |
| 3 | 在 `country.ts` 为所有 `extended.*` 字段添加 `@consumer` JSDoc 注解 | 前端开发 | P1 | 下个迭代 |
| 4 | 为 `usa-extended-aggregator.ts` 补充核心测试（`extractDataArray` + `Promise.allSettled` + `droughtMonitor`） | 测试/前端开发 | P1 | 下个迭代 |
| 5 | 创建 `scripts/field-coverage-check.ts` 字段覆盖度 CI 检查脚本 | 前端开发 | P2 | 本月 |
| 6 | 从 `USAEextendedData` 移除 `grainFutures`（确认 Climate tab 使用独立 API） | 前端开发 | P2 | 本月 |

---

## ⚠️ 待完善 / 已知局限

- **Composable 层的字段消费是间接的**：7 个"疑似未使用"字段实际通过 `use-production-charts.ts` 等 composable 动态构建图表，初次探索时因未深入 composable 层而误判。未来类似审计需要同时 grep `src/views/` 和 `src/utils/` + `src/hooks/`。
- **未覆盖其他 Tab**：本次审计仅针对 USA Tab。Brazil、Australia、EU 等 Tab 可能也有类似问题，建议扩展审计范围。
- **未覆盖 PSD 供需平衡表字段**：`balance-sheet/{country_code}` 端点的 beef 6 字段 + cattle 13 字段未纳入本次审计（前端可能在其他页面使用）。
- **数据量估算是粗略的**：`usaPdsi` 的实际数据量取决于数据库中的年份范围，未实际查询验证。

---

## 📚 数据来源 & 成员产出索引

- **Explore 团队（前端探索 v2）**：USA Tab 5 个 Composite 段 + 35-40 个图表明细 + API 端点清单 + 初步未使用字段列表
- **Explore 团队（后端探索）**：后端所有 API 端点 + PSD 数据表结构 + 数据库文件清单 + 35 张 USA 表的完整字段列表
- **Cody（代码审查师）**：9 个发现项按严重度排序 + 量化估算 + 清理优先级建议
- **Tessa（测试专家）**：逐字段 grep 验证消费路径 + 修正 7 个误判 + 确认真正未使用的 2 个字段 + 测试债评估 + 自动化检测方案设计

---

> 本报告由工程保障团队 AI 协作生成，关键决策（特别是"是否移除 `nassCattleInventory`"）请由人类工程负责人复核后执行。
