# Insight 菜单 Bottom-Up 重构方案

> 基于后端实际逻辑：9 国独立预测 → 加总合成总量日期：2026-06-28

## 一、约束条件

| 约束     | 内容                           |
| -------- | ------------------------------ |
| 后端路径 | Bottom-Up 唯一，无 Top-Down    |
| 预测实体 | 8 国 + 其他国家 = 9 个独立模型 |
| 总量     | 各实体预测值加总，非独立模型   |
| 置信区间 | Bootstrap（回退 ±10%）         |

---

## 二、新设计：2 Tab 结构

```
┌─────────────────────────────────────────────────┐
│  Hero 区域：总量预测 + 核心指标 + 操作按钮        │
├─────────────────────────────────────────────────┤
│  [ 总览 ]  [ 诊断 ]                              │ ← 2 个 Tab
├─────────────────────────────────────────────────┤
│  Tab 总览：                                      │
│  ┌─────────────────────┐ ┌───────────────────┐  │
│  │ 进口量走势图（9国+总计）│ │ 国别份额图        │  │
│  │ 折线图 × 10 条系列    │ │ 堆叠面积图/环形图  │  │
│  └─────────────────────┘ └───────────────────┘  │
│  ┌─────────────────────────────────────────────┐│
│  │ 分国预测摘要表（9 行：国家/模型/MAPE/预测值）  ││
│  └─────────────────────────────────────────────┘│
├─────────────────────────────────────────────────┤
│  Tab 诊断：                                      │
│  ┌────────────┐ ┌─────────────────────────────┐│
│  │ 国别选择器  │ │ 诊断图表 × N                 ││
│  │ 下拉/标签   │ │ 残差直方图/ACF/PACF/相空间     ││
│  │ 9 国 + 汇总 │ │                              ││
│  └────────────┘ └─────────────────────────────┘│
└─────────────────────────────────────────────────┘
```

### 为什么从 3 Tab 变成 2 Tab？

| 旧 Tab | 内容 | 决策 | 理由 |
| --- | --- | --- | --- |
| 总览 | 走势图 + 份额 + 分国摘要 | **保留，强化** | 预测结论的核心展示 |
| 结构 | 因子分析 + 季节分解 | **移除 Tab，进设置面板** | 因子分析是训练前的探索工具，季节分解是诊断辅助，都不应该是主 Tab |
| 诊断 | 模型诊断图表 | **保留，重构** | 按国别展示模型质量，是 Bottom-Up 最需要的验证视图 |

因子分析面板从 Tab 迁到设置面板的独立 Section（与季节性设置同级），需要时打开设置面板查看，不占主界面。

---

## 三、Tab 1「总览」详细设计

### 3.1 Hero 区域（精简）

```
┌────────────────────────────────────────────────────────┐
│  预测总量：XXX 吨       │  Bottom-Up 加权 MAPE：X.X%   │
│  预测区间：[XXX, XXX]   │  训练实体：9/9 成功           │
│                         │  特征数：XX                  │
│  [训练模型] [统一设置] [版本管理]                        │
└────────────────────────────────────────────────────────┘
```

**变化**：移除旧版「模型推荐」卡片（Top-Down 产物）。国别贡献排行内嵌到走势图下方。

### 3.2 进口量走势图（主图）

10 条折线，区分历史段（实线）和预测段（虚线/半透明）：

| 系列     | 颜色           | 线宽     | 说明   |
| -------- | -------------- | -------- | ------ |
| 总计     | `#14b8ff` 青色 | 3px 粗线 | 最突出 |
| 巴西     | `#a3e635` 绿   | 2px      |        |
| 阿根廷   | `#f59e0b` 橙   | 2px      |        |
| 乌拉圭   | `#ef4444` 红   | 2px      |        |
| 澳大利亚 | `#c084fc` 紫   | 2px      |        |
| 新西兰   | `#60a5fa` 蓝   | 2px      |        |
| 美国     | `#fb7185` 粉   | 2px      |        |
| 智利     | `#fbbf24` 黄   | 2px      |        |
| 玻利维亚 | `#34d399` 翠   | 2px      |        |
| 其他国家 | `#94a3b8` 灰   | 2px      |        |

交互：

- Legend 可切换各系列显示/隐藏
- 鼠标悬浮显示各系列当月数值
- 预测起点竖线标记
- 总计线带 Bootstrap 置信区间带

### 3.3 国别份额图（辅图）

- 堆叠面积图或环形图
- 展示 9 个实体在最新预测期（或历史最后一期）的份额占比
- 与走势图时间轴联动

### 3.4 分国预测摘要表

```
┌──────────┬──────────────┬──────────┬───────┬────────┐
│ 国家     │ 模型         │ 预测值   │ MAPE  │ 状态   │
├──────────┼──────────────┼──────────┼───────┼────────┤
│ 巴西     │ SARIMA(2,1,1)│ XXX 吨   │ 3.2%  │ ✅     │
│ 阿根廷   │ ARIMA(1,1,0) │ XXX 吨   │ 5.1%  │ ✅     │
│ ...      │ ...          │ ...      │ ...   │ ...    │
│ 其他国家 │ SeasonalNaive│ XXX 吨   │ 8.7%  │ ✅     │
├──────────┼──────────────┼──────────┼───────┼────────┤
│ 合计     │ Bottom-Up    │ XXX 吨   │ 4.3%* │ —     │
└──────────┴──────────────┴──────────┴───────┴────────┘
* 加权平均 MAPE
```

---

## 四、Tab 2「诊断」详细设计

### 4.1 国别选择器

```
┌──────────────────────────────────────────────────────────┐
│ 查看国别诊断： [巴西 ▼]  ← 下拉含 9 国 + 「汇总（全部）」 │
│                                                          │
│  快速切换： 巴西 阿根廷 乌拉圭 澳大利亚 新西兰 美国        │
│            智利 玻利维亚 其他国家  汇总                   │
└──────────────────────────────────────────────────────────┘
```

选「巴西」→ 展示巴西模型的残差直方图、ACF、PACF、QQ 图、滚动 MAPE

选「汇总」→ 展示聚合诊断（各国 MAPE 对比柱状图 + 总体残差分布）

### 4.2 诊断图表（每国 5 类）

| #   | 图表       | 数据来源                                   | 用途             |
| --- | ---------- | ------------------------------------------ | ---------------- |
| 1   | 残差直方图 | `countryDiagnosticsMap[country].residuals` | 残差分布是否正态 |
| 2   | 残差 ACF   | 诊断 builder 计算                          | 残差是否有自相关 |
| 3   | 残差 PACF  | 诊断 builder 计算                          | 同上，偏自相关   |
| 4   | QQ 图      | 诊断 builder 计算                          | 正态性检验       |
| 5   | 滚动 MAPE  | 诊断 builder 计算                          | 预测稳定性       |

汇总视图额外包含：

- **多国 MAPE 对比柱状图**：9 国按 MAPE 排序
- **各国预测值瀑布图**：展示各实体贡献到总量的分解

---

## 五、设置面板重构

### 5.1 新 Section 列表（6 个有效）

| #   | Section         | 标题                | 变化                             |
| --- | --------------- | ------------------- | -------------------------------- |
| 1   | SourceSection   | 数据源配置          | **保留**                         |
| 2   | ForecastSection | 基础设置            | **保留**                         |
| 3   | CountrySection  | 分国预测模型        | **增强为设置面板核心**           |
| 4   | SeasonalSection | 季节分解 & 运行参数 | **保留，并入因子分析入口**       |
| 5   | MapeSection     | MAPE 评估           | **保留**                         |
| 6   | DisplaySection  | 显示偏好            | **精简**（移除模型家族相关选项） |

### 5.2 删除的 Section

| Section | 原因 |
| --- | --- |
| AdvancedSection（模型策略选择） | Top-Down 产物：模型家族选择（ARIMA vs XGBoost vs Ensemble）不适用于 Bottom-Up |
| MlFeatureSection（ML 特征配置） | Top-Down 产物：特征工程配置对每个国家模型独立不适用，由 `CountryModelConfigPopover` 替代 |

### 5.3 新增/增强的 Section

#### CountrySection（增强）

```
┌──────────────────────────────────┐
│ 分国预测模型              ▼     │
├──────────────────────────────────┤
│                                  │
│  [巴西] model: auto ▼  配置 ⚙   │
│   当前最佳: SARIMA(2,1,1)        │
│   MAPE: 3.2%                     │
│                                  │
│  [阿根廷] model: auto ▼  配置 ⚙  │
│   当前最佳: ARIMA(1,1,0)         │
│   MAPE: 5.1%                     │
│                                  │
│  ... (9 国 x 可折叠行)          │
│                                  │
│  ⚠ 智利、玻利维亚：数据稀疏      │
│     仅支持轻量模型               │
│                                  │
└──────────────────────────────────┘
```

变化：

- 9 国改为可折叠行（非 grid），节省空间
- 每行显示：当前最佳模型 + 上次训练 MAPE（如有）
- 稀疏国家（智利/玻利维亚）标注限制
- 点击「配置 ⚙」打开 `CountryModelConfigPopover`

#### 新增：FactorSection（因子分析入口）

```
┌──────────────────────────────────┐
│ 因子分析                  ▼     │
├──────────────────────────────────┤
│  [打开因子分析面板 →]            │
│  对训练数据进行特征重要性分析、   │
│  相关性矩阵、多元共线性检测       │
└──────────────────────────────────┘
```

原 `InsightStructureTab` 中的 `FactorAnalysisPanel` 作为抽屉式弹窗从设置面板打开。

---

## 六、文件变更清单

### 删除（8 个文件）

```
src/views/market-analysis/insight/components/InsightStructureTab.vue
src/views/market-analysis/insight/components/MultiModelDiagnosticsSummary.vue
src/views/market-analysis/insight/components/ModelVisibilityChips.vue
src/views/market-analysis/insight/components/settings-sections/AdvancedSection.vue
src/views/market-analysis/insight/components/settings-sections/MlFeatureSection.vue
src/views/market-analysis/insight/components/settings-sections/ModelToggleSection.vue
src/views/market-analysis/insight/composables/useMultiModelVisibility.ts
src/views/market-analysis/insight/styles/_diagnostic.scss  ← 重写
```

### 新增（4 个文件）

```
src/views/market-analysis/insight/components/CountryDiagnosticView.vue     ← 国别诊断容器
src/views/market-analysis/insight/components/settings-sections/FactorSection.vue  ← 因子分析入口
src/views/market-analysis/insight/composables/charts/useCountryLineChart.ts      ← 多国走势图
src/views/market-analysis/insight/composables/useCountryDiagnostics.ts    ← 国别诊断状态管理
```

### 修改（12 个文件）

```
src/views/market-analysis/insight/index.vue                              ← Tab 从 3→2，模板重构
src/views/market-analysis/insight/components/InsightOverviewTab.vue      ← 走势图换多国折线图
src/views/market-analysis/insight/components/InsightDiagnosticTab.vue    ← 国别诊断重构
src/views/market-analysis/insight/components/InsightSettingsPanel.vue    ← 移除 2 个 Section，加 FactorSection
src/views/market-analysis/insight/components/CountryForecastSummary.vue  ← 表格列优化
src/views/market-analysis/insight/components/CountryModelSelector.vue    ← 改为折叠行
src/views/market-analysis/insight/components/CountryModelConfigPopover.vue ← 加 ML 特征配置
src/views/market-analysis/insight/composables/useInsightState.ts         ← 常量对齐
src/views/market-analysis/insight/composables/useInsightComputed.ts      ← 移除模型家族 computed
src/views/market-analysis/insight/composables/useInsightCharts.ts        ← 图表实例更新
src/views/market-analysis/insight/composables/useInsightLifecycle.ts     ← 生命周期调整
src/views/market-analysis/insight/styles/insight-theme.scss              ← 移除 _diagnostic 旧样式引用
src/store/modules/market-insight/main.ts                                 ← 清理模型家族字段
```

**总计**：删除 8，新增 4，修改 13 = 25 个文件

---

## 七、实现顺序

| 阶段 | 内容 | 依赖 |
| --- | --- | --- |
| **Phase 1** | 清理：删除废弃文件 + Store 清理模型家族字段 | 无 |
| **Phase 2** | 新增 `useCountryLineChart.ts`（多国走势图 composable） | Phase 1 |
| **Phase 3** | 重写 `InsightOverviewTab.vue`（多国走势图 + 份额图 + 摘要表） | Phase 2 |
| **Phase 4** | 新增 `CountryDiagnosticView.vue` + `useCountryDiagnostics.ts` | Phase 1 |
| **Phase 5** | 重写 `InsightDiagnosticTab.vue`（国别诊断） | Phase 4 |
| **Phase 6** | 重构设置面板：删 Advanced/MlFeature，增 FactorSection，改 CountrySection | Phase 1 |
| **Phase 7** | 更新 `index.vue`（2 Tab）+ 生命周期 + 常量对齐 | Phase 3-6 |
| **Phase 8** | 样式清理 + 全链路验证 | Phase 1-7 |

---

## 八、与当前状态的差异总结

| 维度         | 当前                     | 新设计                         |
| ------------ | ------------------------ | ------------------------------ |
| Tab 数       | 3（总览/结构/诊断）      | 2（总览/诊断）                 |
| 因子分析     | 独立 Tab                 | 设置面板内的弹出面板           |
| 季节分解     | 独立 Tab 内卡片          | 仅在设置面板 SeasonSection 中  |
| 走势图       | 总计折线 + 国别份额堆叠  | 多国折线（9+1）+ 份额图        |
| 诊断视图     | 按模型家族（15 个）      | 按国家（9 实体 + 汇总）        |
| 设置面板     | 8 Section                | 6 Section（删 2，增 1）        |
| 模型推荐     | Hero 卡片（已空）        | 移除此 UI 区域                 |
| 回测偏差     | 诊断 Tab（已空）         | 不展示（已无此数据）           |
| 多模型诊断表 | 总览 Tab 底部（15 模型） | 移除此组件                     |
| ML 特征配置  | 独立 Section             | 并入 CountryModelConfigPopover |

---

## 九、风险点

1. **SeasonalSection 仍然复杂**（13 项配置）— 如需精简可在 Phase 6 一并处理
2. **MlFeatureSection 删除后**，原 ML 特征配置逻辑需迁移到 `CountryModelConfigPopover` 或评估是否仍需
3. **Composables 依赖链**— `useInsightComputed.ts` 和 `useInsightActions.ts` 引用了大量模型家族概念，需仔细解耦
4. **Store 字段清理**— `modelDetailMap`（15模型）和 `modelResults` 与 Bottom-Up 不兼容，但可能被其他页面引用，需 grep 确认

---

## 十、不做的事

- ❌ 不新增后端端点（现有 26 个足够）
- ❌ 不改动数据流管线（Bottom-Up 链路已验证）
- ❌ 不拆分 Composables（本次聚焦功能对齐，代码行数问题后续单独处理）
- ❌ 不改动 ChartErrorBoundary、TrainingProgressBar（稳定可用）
- ❌ 不改路由结构（`/market-analysis/insight` 路径不变）
