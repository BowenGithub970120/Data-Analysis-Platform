# 阿根廷 Dashboard 遗漏字段补全报告

**日期**：2026-07-29 **工作流**：工作流 5（技术债评估）延伸 — 数据缺口补全 **参与成员**：Cody（code-reviewer）、Archi（architect）、Tessa（testing-expert）

---

## 📌 TL;DR（执行摘要）

- 基于审计报告 `data-gap-argentina-unused-fields-2026-07-30.md` 发现的遗漏字段，全量补入前端对应 Section
- 涉及 4 个 Section（S2 养殖 / S3 屠宰 / S4 消费 / S5 出口），新增 **9 个图表**，修改 **6 个文件**
- 补全后字段利用率从约 56% 提升至约 85%+（mag_entrada_consignatario 仍待后续评估）
- 所有修改零新增 TypeScript 错误，零新增 ESLint 错误

---

## 🎯 核心结论卡片

| 项目       | 内容                                            |
| ---------- | ----------------------------------------------- |
| 整体评级   | 🟢 通过                                         |
| 新增图表数 | 9 个                                            |
| 修改文件数 | 6 个                                            |
| 阻塞项数量 | 0                                               |
| 建议下一步 | 评估 mag_entrada_consignatario 是否需要前端展示 |

---

## 🔍 补全明细（按 Section）

### S2 养殖（ArgentinaLiveCattleSection.vue + composable）

| 数据源              | 后端表               | 新增图表            | 负责成员 |
| ------------------- | -------------------- | ------------------- | -------- |
| 犊牛/轻型牛活重价格 | `magyp_cattle_price` | `cattlePriceOption` | Archi    |

**修改文件**：

- `src/utils/cattle-global/argentina-data.ts`：补充 `cattlePriceData` interface 字段 + 数据加载逻辑
- `src/views/market-analysis/cattle-global/composables/use-argentina-live-cattle-charts.ts`：新增 `cattlePriceOption` computed（第134-159行）
- `src/views/market-analysis/cattle-global/components/argentina/ArgentinaLiveCattleSection.vue`：模板新增 ChartTableCard（第42-49行）

### S3 屠宰（ArgentinaMidstream.vue）

| 数据源 | 后端表/列 | 新增图表 | 负责成员 |
| --- | --- | --- | --- |
| 双轴图合并 | 屠宰量 + 产量 | `b1DualAxisOption` | code-reviewer-2 |
| 犊牛+轻型牛价格 | `magyp_industry_indicators` TERNERO/LIVIANO | `calfPriceOption` | code-reviewer-2 |
| 分品类平均胴体重 | `ipcva_avg_weights` 7品类 | `avgWeightCategoryOption` | code-reviewer-2 |
| 月度总产量 | `ipcva_production` Total_MensualTN | `monthlyProductionOption` | code-reviewer-2 |

**修改文件**：

- `src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue`

### S4 消费（ArgentinaBeefPriceSection.vue）

| 数据源 | 后端表/列 | 新增图表 | 负责成员 |
| --- | --- | --- | --- |
| 零售综合4部位价格 | `mag_resumen_precios` MINORISTA/INDEC | `retailPriceOption` | Archi |
| 人均消费移动平均 | `mag_resumen_precios` PER CAPITA/PROMEDIO MOVIL | `perCapitaMAOption` | Archi |

**修改文件**：

- `src/views/market-analysis/cattle-global/components/argentina/ArgentinaBeefPriceSection.vue`

### S5 出口（ArgentinaTradeSection.vue）

| 数据源       | 后端表/列                                | 新增图表                | 负责成员 |
| ------------ | ---------------------------------------- | ----------------------- | -------- |
| 牛肉出口额   | `mag_resumen_precios` EXPORTACION/Valor  | `exportValueOption`     | Tessa    |
| 牛肉出口均价 | `mag_resumen_precios` EXPORTACION/Precio | `exportUnitPriceOption` | Tessa    |

**修改文件**：

- `src/views/market-analysis/cattle-global/components/argentina/ArgentinaTradeSection.vue`

### 数据层（argentina-data.ts）

| 修改项 | 说明 | 负责成员 |
| --- | --- | --- |
| Interface 新增字段 | `cattlePriceData`, `avgWeightByCategory`, `ipcvaProductionFull`, `resumenPreciosData` | code-reviewer |
| 数据加载逻辑 | 4 张新表的 `rowsToRecord` 映射 + 日期过滤 | code-reviewer |

---

## ✅ 行动清单

| #   | 行动                                              | 负责角色  | 紧急度 | 预期完成   |
| --- | ------------------------------------------------- | --------- | ------ | ---------- |
| 1   | 运行 `vue-tsc --noEmit` 全项目验证                | 开发者    | P0     | 已完成     |
| 2   | 前端页面功能验证：所有新增图表数据展示正常        | 开发者    | P1     | 待手动验证 |
| 3   | 评估 `mag_entrada_consignatario` 是否需要前端展示 | 产品/开发 | P2     | 待评估     |
| 4   | 评估 `ipcva_consumption` 是否需要独立 Section     | 产品/开发 | P2     | 待评估     |

---

## ⚠️ 待完善 / 已知局限

- `mag_entrada_consignatario`（入场数据）和 `ipcva_consumption`（消费数据）两张表暂未接入前端，需产品决策是否展示
- `ipcva_production` 仅使用了 Total_MensualTN 列，其余 19 列（分品类产量明细）可作为下钻视图的候选
- 所有新增图表均使用 `buildMultiLineChart` / `buildSimpleLineChart` / `buildStackedLineChart` builder，图表样式与现有图表保持一致

---

## 📚 数据来源 & 成员产出索引

- code-reviewer（科迪）：数据层 `argentina-data.ts` 接口扩展与数据加载逻辑
- code-reviewer-2（科迪2）：`ArgentinaMidstream.vue` 双轴图合并 + 3 个新图表
- architect（阿奇）：`ArgentinaBeefPriceSection.vue` 零售价格 + 人均消费图表
- testing-expert（泰莎）：`ArgentinaTradeSection.vue` 出口额 + 出口均价图表
- architect-2（阿奇2）：S2 composable + `ArgentinaLiveCattleSection.vue` 犊牛价格图表
- 审计基线报告：`deliverables/engineering-assurance/data-gap-argentina-unused-fields-2026-07-30.md`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
