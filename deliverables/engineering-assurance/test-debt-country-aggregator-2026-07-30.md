# 测试债清理：country-aggregator.test.ts

**日期**：2026-07-30 **工作流**：5（技术债评估 — 测试债清理变体） **参与成员**：主理人（Zhen）直接执行（TeamCreate 工具本次不可用，且用户要求"直接动手"；未伪造成员产出）

---

## 📌 TL;DR（执行摘要，3-5 行）

- **目标文件 `country-aggregator.test.ts` 测试债已清理：11 失败 → 12/12 全绿** ✅
- 根因三类：① `extractAusSlaughterVsMeat` mock 返回形状错误（返回 `[]` 却被当 `{slaughter,production}` 对象消费）；② 10 个被 aggregator 导入的 extractor **缺失 mock**（vitest auto-mock 成返回 undefined 的 `vi.fn`，隐患）；③ 2 处 `fetchCountryTables` 断言过时（单参数 vs 实际双参数）。
- 验证：`vitest run` 该文件 **12 passed (12)**；全量 cattle-global 目录 **336 passed / 9 failed（剩 9 失败均在两个无关文件）**。
- 剩余 9 失败为独立历史债（`brazil-trade-section.test.ts` 7 + `dashboard-loaders.test.ts` 2），**非本次范围**。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                     |
| ---------- | -------------------------------------------------------- |
| 整体评级   | 🟢 通过（本次清理范围）                                  |
| 阻塞项数量 | 0                                                        |
| 关键行动项 | 3 条（剩余债清理 + 提交）                                |
| 建议下一步 | 清理 `brazil-trade-section` / `dashboard-loaders` 历史债 |

---

## 🔍 债务清单 + 优先级

> 下列债务**均已修复**。优先级按公式 `Priority = (Impact + Risk) × (6 - Effort)` 给出"若未修复"的紧迫度评估（Impact/Risk 1-5，Effort 1-5，低 Effort 得分高）。

| # | 债务 | 类别 | 根因（源码级核对） | 影响 | 修复 | Impact | Risk | Effort | Priority |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `extractAusSlaughterVsMeat` mock 返回 `[]` | 测试债/正确性 | `country-aggregator.ts:355-366` 消费 `raw.slaughter.data` / `raw.production.data`，但 mock（原 L109）返回 `[]` → `raw.slaughter` 为 undefined → 抛 "reading 'data'" | 阻塞全文件：11/12 it 抛异常全红 | 改为 `vi.fn(() => ({ slaughter: { data: [] }, production: { data: [] } }))` | 5 | 5 | 1 | **(5+5)×5=50** |
| 2 | 10 个 extractor mock 缺失 | 测试债/健壮性 | aggregator 顶部 import（L19-92）共导入 50+ extractor，但 mock 工厂（L45-115）漏掉 10 个：core 7（`extractCountryPriceSeries/extractGradePrices/extractRegionalBreakdown/extractCategoryBreakdown/extractUKRetailPrices/extractUKDeadweightByDimension/extractUKSlaughterByDimension`）+ extended 3（`extractComextTrade/extractEuroSlaughterByAge/extractEuroPriceIndex`）。缺失者被 vitest auto-mock 成返回 undefined 的 `vi.fn`，当前仅赋值不崩，但引入"假绿"隐患 | UK/countryPrices 当前不崩但脆弱；将来加 uk 测试或重构加对象消费即莫名崩 | 补 `vi.fn(() => [])`（消费点 L418-426/L434-438 均为直接赋值，数组安全） | 3 | 4 | 1 | **(3+4)×5=35** |
| 3 | 2 处 `fetchCountryTables` 断言过时 | 测试债/断言 | 实际调用 `fetchCountryTables(countryId, dateRange)`（`country-aggregator.ts:152` 双参数），断言仍写单参数 `toHaveBeenCalledWith('brazil')` | 2 it 失败（`should call both` / `should accept dateStart and dateEnd`） | 无日期用例改 `('brazil', undefined)`；有日期用例改 `('brazil', expect.anything())`（实际传对象匹配） | 2 | 2 | 1 | **(2+2)×5=20** |

> 注：`expect.anything()` **不匹配 `undefined`**（vitest 语义），故无日期用例必须显式写 `undefined`；有日期用例实际第二参数为对象，可用 `expect.anything()`。

---

## 🧪 验证结果（修复后）

- `npx vitest run country-aggregator.test.ts` → **Test Files 1 passed / Tests 12 passed (12)** ✅
- `npx vitest run src/utils/cattle-global src/views/market-analysis/cattle-global` → **Tests 336 passed / 9 failed (345)**；9 failed 分布：
  - `brazil-trade-section.test.ts`：**7 failed**（SECEX 出口/进口/合并图、HS6/HS8 ref、chartCount）—— 巴西贸易组件，与本次无关
  - `dashboard-loaders.test.ts`：**2 failed**（注册 19 tabs 完整性、`getRegisteredLoaders` 返回 19 项）—— dashboard 注册表，与本次无关
- 本次改动**未引入任何新失败**（aggregator 从 11→0）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | （已完成）修复 `country-aggregator.test.ts` 11 失败 → 12/12 全绿 | 主理人 | P0 | 已完成 |
| 2 | 清理 `brazil-trade-section.test.ts` 7 失败（SECEX 图结构/HS ref/chartCount 断言与组件实际不符） | 测试 | P2 | 待排期 |
| 3 | 清理 `dashboard-loaders.test.ts` 2 失败（注册表 19 tabs 断言，疑似实际注册数 ≠ 19） | 测试 | P2 | 待排期 |
| 4 | 提交累积未提交改动（含本次测试修复 + 此前乌拉圭系列改动） | 仓库 | P3 | 待拍板 |

---

## ⚠️ 待完善 / 已知局限

- 本次**未扩大改动面**：仅修 `country-aggregator.test.ts` 内因缺失 mock / 形状错误 / 过时断言导致的失败，未触碰其他文件。
- `brazil-trade-section` / `dashboard-loaders` 的 9 失败是**此前多轮累积的独立历史债**，根因不在本次接线/清理范围，已列为 #2/#3 待办。
- 缺失的 10 个 mock 统一返回 `[]`：赋值点安全，但若将来这些 extractor 的真实返回为对象且组件层做对象消费，对应单测需再校准（当前不在本文件断言路径内）。

---

## 📚 数据来源 & 成员产出索引

- 主理人（Zhen）直接执行：源码级核对 `country-aggregator.ts` 全部 import（L19-92）vs `country-aggregator.test.ts` mock 工厂（L45-115），定位 10 个缺失导出 + 1 个形状错误 + 2 处过时断言；执行修复；`vitest` 验证 12/12。
- 测试验证证据：`vitest run country-aggregator.test.ts` → 12 passed。
- 本任务因 `TeamCreate` 工具不可用且用户明确要求"直接动手"，故未走"建立团队 → 调度成员"正式流程，未伪造成员产出；如严格遵循协作纪律，建议后续对 #2/#3 剩余债清理时调度 `testing-expert`（泰莎）做独立评估。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
