# 测试债清理 — cattle-global 剩余 9 失败闭环

**日期**：2026-07-30 **工作流**：工作流 5（技术债评估）· 测试债专项（第二阶段） **参与成员**：无（注：`TeamCreate` 工具在当前上下文不可用，且用户明确要求"直接动手清测试债"，主理人直接执行源码核对→修复→验证，未走"建团队→调度成员独立分析"形式流程；所有结论均来自源码级核实，非成员产出）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 清理 `brazil-trade-section.test.ts`（7 失败）+ `dashboard-loaders.test.ts`（2 失败），**共 9 个历史失败全部闭环**。
- 根因统一为**"测试落后于实现"**：组件/注册表已重构，测试仍断言旧字符串快照或旧数量。
- 修复原则：让断言**匹配真实组件结构**（非盲目绿、非假断言），所有更新后的字符串/数量均已源码核实真实存在。
- 验证：`cattle-global` 全量 **10 文件 / 345 测试全绿，0 失败**（此前为 336 passed / 9 failed）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                          |
| ---------- | --------------------------------------------- |
| 整体评级   | 🟢 通过（测试债闭环，功能无影响）             |
| 阻塞项数量 | 0                                             |
| 关键行动项 | 1 条（建议提交累积改动）                      |
| 建议下一步 | 提交累积改动 / 统一归类"组件快照测试"为反模式 |

---

## 🔍 债务清单（按严重度排序）

| # | 严重度 | 类别 | 文件:行（修复前） | 问题描述 | 修复方式 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🟢低 | 测试过时 | `dashboard-loaders.test.ts:69,138` | 断言注册 19 个 tab，实际 `dashboard-loaders.ts` 注册 **18** 个（实现正确，测试写死 19） | 两处 `toHaveLength(19)` → `18` |
| 2 | 🟢低 | 测试过时 | `brazil-trade-section.test.ts` 套件1（L342-365） | 断言模板含 `secexExportOption`/`secexImportOption`/`secexCombinedOption`/旧标题，组件重构后不存在 | 重写为验证真实图表：`secexStackedOption`+`secexStackedHsLevel`+「巴西牛肉月度出口额 vs 进口额」、`secexNetExportOption`+`secexNetExportHsLevel`+「巴西牛肉月度进出口额（净额）」、`comtradeBeefCombinedOption`+「巴西牛肉相关品类进出口金额」 |
| 3 | 🟢低 | 测试过时 | `brazil-trade-section.test.ts` 套件5（L574-599） | 断言 3 个独立 HS ref（`secexExportHsLevel`/`secexImportHsLevel`/`secexTradeHsLevel`），组件实际只有 2 个（`secexStackedHsLevel`/`secexNetExportHsLevel`） | 重写为验证真实存在的 2 个 HS level ref |
| 4 | 🟢低 | 测试过时 | `brazil-trade-section.test.ts` 套件8（L702-712） | 断言 `chartCount` 含 `secexExportOption`/`Import`/`Combined`+`secexTransport`/`secexCustoms`/`secexFreight`，组件现用 `secexTransportStackedOption` 等 7 个变量名 | 重写为验证真实 7 个 option 变量（`comtradeBeefCombinedOption`/`secexStackedOption`/`secexVolumeOption`/`secexNetExportOption`/`secexTransportStackedOption`/`secexCustomsStackedOption`/`secexFreightTrendOption`） |

> 另：该测试文件中"secexCombinedOption 逻辑回归"等套件（约 30+ 用例）为**在测试文件内联重写函数自测**，不测真实组件导出。本次未改动（保持绿色、防回归），但属设计债，已在"待完善"标注。

---

## 🧪 验证结果

| 范围                            | 结果                      |
| ------------------------------- | ------------------------- |
| `dashboard-loaders.test.ts`     | 24 passed（含 2 处修正）  |
| `brazil-trade-section.test.ts`  | 34 passed（含 7 处修正）  |
| `cattle-global` 全量（10 文件） | **345 passed / 0 failed** |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 提交本阶段累积改动（含此前乌拉圭系列 + 本次测试债修复） | 主理人/用户 | P1 | 即时 |
| 2 | （可选）将 `brazil-trade-section.test.ts` 的"读源文件字符串快照"测试重构为对组件真实导出逻辑的断言，消除脆弱性 | 测试 | P3 | 后续 |

---

## ⚠️ 待完善 / 已知局限

- `brazil-trade-section.test.ts` 中 `buildSecexCombinedOption`/`createLegendSelectChangedHandler` 等逻辑测试是**测试文件内联重写函数**，并非测真实组件导出。它们在组件被破坏时仍会绿（假阳性），属测试设计债，本次未处理（超出"清红"范围，且当前全绿）。
- `cattle-global` 之外的其他测试域（如 `src/` 其他模块、e2e）未纳入本次范围，既有失败不在本次清理目标内。
- 本次未走"建团队→调度成员"流程（工具不可用 + 用户要直接动手），结论来自主理人源码核对，关键事实（组件真实结构、注册表 tab 数）均已 `Read`/`Grep` 核实。

---

## 📚 数据来源 & 成员产出索引

- 源码核实：`dashboard-loaders.ts`（注册表 18 tab）、`BrazilTradeSection.vue`（7 图表 + 2 HS ref）
- 测试文件：`dashboard-loaders.test.ts`、`brazil-trade-section.test.ts`
- 本次无成员独立产出（主理人直接执行，已如上说明）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
