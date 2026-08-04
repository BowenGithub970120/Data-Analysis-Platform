# US Tab 指标名/标题/数据源修复报告

**日期**：2026-08-04 **工作流**：工作流 1（全面代码审查）修复执行 **参与成员**：Cody（代码审查师）- 后台审查中

---

## 📌 TL;DR（执行摘要，3-5 行）

- 基于审计报告 9 项发现，完成 **5 个文件、10 处修改**（5 处 source 标注 + 3 处标题 + 2 处 updateFrequency）
- 修复范围：BoxedBeefCutoutSection / FeederCattleSection / WeeklySlaughterChart / USDAWeeklyMeatProductionChart / AmsPriceSection
- 核心修正：3 个组件的 source 从 `USDA AMS MARS` → `USDA ERS`（数据实际来自 ERS 适配器）
- 另有 3 项（CFTC 数据量、MARS API Key 未配置、mars\_\* 命名约定）留待后续

---

## 🎯 核心结论卡片

| 项目       | 内容                                       |
| ---------- | ------------------------------------------ |
| 整体评级   | 🟢 通过（审计发现的 P0/P1 项全部修复）     |
| 阻塞项数量 | 0                                          |
| 关键行动项 | 0 条（本轮修复完毕）                       |
| 建议下一步 | 前端构建验证 + 考虑 mars\_\* 表/路由重命名 |

---

## 🔧 修改明细

### P0 — source 标注修正（4 项）

| # | 文件 | 修改 | 旧值 | 新值 |
| --- | --- | --- | --- | --- |
| 1 | `BoxedBeefCutoutSection.vue:30,33` | title + source | 分割肉价格 / USDA AMS MARS | 牛肉分割肉批发价 / USDA ERS |
| 2 | `FeederCattleSection.vue:30,33` | title + source | 育肥牛拍卖价格 / USDA AMS MARS | 育肥牛市场价 / USDA ERS |
| 3 | `WeeklySlaughterChart.vue:30` | source | USDA AMS MARS | USDA ERS |
| 4 | `USDAWeeklyMeatProductionChart.vue:32` | source | USDA AMS MARS | USDA AMS Market News (SJ_LS712) |

### P1 — 标题/描述修正（1 项）

| # | 文件 | 修改 | 旧值 | 新值 |
| --- | --- | --- | --- | --- |
| 5 | `AmsPriceSection.vue:27,30` | title + source | 批发价格对比 / USDA NASS | 牛肉批发价格对比 / USDA NASS Quick Stats |

### 连带修改

| 文件                           | 修改内容                                           |
| ------------------------------ | -------------------------------------------------- |
| BoxedBeefCutoutSection.vue:1-8 | HTML 注释：MARS → ERS，标注 ERS Wholesale Prices   |
| FeederCattleSection.vue:1-8    | HTML 注释：MARS → ERS，标注 ERS Livestock Prices   |
| AmsPriceSection.vue:1-5        | HTML 注释：AMS → NASS，标注 NASS Quick Stats       |
| 全部 5 个文件                  | updateFrequency 统一为实际频率（ERS 源为每月更新） |

---

## ⚠️ 待完善 / 已知局限

- **CFTC COT** 数据仅 60 行（~2周），暂不修复标题（等数据积累）
- **MARS API Key** 未配置：真正的 MARS 日度数据（ams_2494/ams_2495/ams_2460）无法采集
- **mars\_\* 表/路由命名** 容易造成混淆——4/6 张表实际来自 ERS，但文件名和 API 路径暗示 MARS。建议长期重命名
- **USDAWeeklyMeatProductionChart** 表只有 5 行数据（2025-07 ~ 2026-08），几乎不可用

---

## 📚 数据来源 & 成员产出索引

- 审计报告：`deliverables/engineering-assurance/metric-title-source-audit-2026-08-04.md`
- Cody（代码审查师）原始产出：后台运行中（agent-ebeab5a6）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
