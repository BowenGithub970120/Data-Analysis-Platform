# Insight 菜单巨石组件拆分计划

## 一、现状概览

| 文件 | 行数 | 职责 | 问题 |
|------|------|------|------|
| InsightSettingsPanel.vue | 1769 | 9组设置 + 数据源管理 + 模型管理 + 保存逻辑 | template/script/style 全塞一个文件 |
| useInsightCharts.ts | 1153 | 3个图表的构建/更新/同步/resize | 所有图表逻辑混在一起 |
| useDiagnosticCharts.ts | 1119 | 10+个诊断图表的 option 构建 | 纯函数和状态管理混在一起 |
| index.vue | 852 | 训练编排+生命周期+Hero计算+设置联动+版本管理 | 职责过多 |
| FactorAnalysisPanel.vue | 644 | 因子分析面板 | 独立性强，暂不拆 |

## 二、拆分原则

1. **只动结构不动逻辑** — 不改任何业务逻辑，只做代码搬迁
2. **props/emits 通信** — 子组件不直接调 store 之外的外部 API（store 是共享的可以直连）
3. **逐步拆分** — 按优先级分批，每批拆完跑 vue-tsc + 手动验证
4. **文件命名** — `Settings{Group}Section.vue` 格式，放在 `components/settings-sections/` 目录下

## 三、拆分顺序（按收益/风险比排序）

### 第一批：InsightSettingsPanel.vue（1769行 → ~200行壳 + 9个子组件）

**风险：低**。9组设置之间几乎无交叉依赖，每组只读写自己的 store 字段。

#### 拆分方案

```
components/
  InsightSettingsPanel.vue          (~200行，壳：编排折叠组 + 保存按钮)
  settings-sections/
    SourceSection.vue               (~180行，第1组：数据源配置)
    ForecastSection.vue             (~60行，第2组：基础设置)
    AdvancedSection.vue             (~150行，第3组：高级设置算法调优)
    ModelToggleSection.vue          (~80行，第4组：模型开关)
    DisplaySection.vue              (~70行，第5组：显示偏好)
    MlFeatureSection.vue            (~200行，第6组：机器学习特征)
    SeasonalSection.vue             (~200行，第7组：季节分解&运行参数)
    MapeSection.vue                 (~70行，第8组：MAPE评估)
    CountrySection.vue              (~80行，第9组：分国预测)
```

#### 各组依赖分析

| 组 | 行号范围 | 依赖的 store 字段 | 依赖的外部函数 | 独立性 |
|----|----------|-------------------|---------------|--------|
| source | 5-152 | dataSourceMode, targetCol, targetLabel, selectedFeatureColumns, availableColumns, trainingFeaturePlan | getMarketInsightSourceConfig, setMarketInsightTargetConfig, uploadMarketInsightSource, getMarketInsightAvailableColumns, FeatureColumnTreeSelect | ✅ 独立 |
| forecast | 153-187 | forecastHorizon, targetMonth | — | ✅ 独立 |
| advanced | 188-322 | historyWindow, decayStrength, runtimeConfig | — | ✅ 独立 |
| toggles | 323-374 | enabledModels, modelStore.modelCategories | — | ✅ 独立 |
| display | 375-426 | chartFocus, chartMetricMode | — | ✅ 独立 |
| ml | 427-577 | selectedFeatureColumns, trainingFeaturePlan, modelStore.currentSchema | useInsightComputed (featureConfigSummary) | ⚠️ 依赖 computedModule |
| seasonal | 578-738 | seasonalPeriod, seasonalModel, selectedSeasonalSeries | useInsightComputed (selectedSeasonalKeys) | ⚠️ 依赖 computedModule |
| mape | 739-787 | mapeThreshold, mapeMode | — | ✅ 独立 |
| country | 788-810 | countryModels | CountryModelSelector | ✅ 独立 |

#### 壳组件职责（拆分后 InsightSettingsPanel.vue）

```vue
<template>
  <ElDrawer v-model="visible" title="统一设置面板" size="540px">
    <div class="drawer-settings-body">
      <div class="drawer-settings-scroll">
        <SourceSection :active="activeGroups.includes('source')" @toggle="toggleGroup('source')" />
        <ForecastSection :active="activeGroups.includes('forecast')" @toggle="toggleGroup('forecast')" />
        <AdvancedSection :active="activeGroups.includes('advanced')" @toggle="toggleGroup('advanced')" />
        <ModelToggleSection :active="activeGroups.includes('toggles')" @toggle="toggleGroup('toggles')" />
        <DisplaySection :active="activeGroups.includes('display')" @toggle="toggleGroup('display')" />
        <MlFeatureSection :active="activeGroups.includes('ml')" @toggle="toggleGroup('ml')" />
        <SeasonalSection :active="activeGroups.includes('seasonal')" @toggle="toggleGroup('seasonal')" />
        <MapeSection :active="activeGroups.includes('mape')" @toggle="toggleGroup('mape')" />
        <CountrySection :active="activeGroups.includes('country')" @toggle="toggleGroup('country')" />
      </div>
      <div class="drawer-footer">
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" :loading="savingSettings" @click="saveSettingsOnly">保存设置</ElButton>
      </div>
    </div>
  </ElDrawer>
</template>
```

壳只管：
- `activeGroups` 折叠状态
- `saveSettingsOnly()` 保存按钮（调 buildRuntimePayload + saveMarketInsightRuntimeConfig + emit('saved')）
- `visible` 双向绑定

#### 依赖处理

- **ml 和 seasonal 组依赖 computedModule**：通过 props 传入所需的 computed 值（featureConfigSummary / selectedSeasonalKeys），或子组件内部自行调 `useInsightComputed`（但会重复初始化）。**推荐 props 传入**。
- **source 组的 onMounted 加载**：移到 SourceSection.vue 的 onMounted 里
- **saveTargetConfig**：留在 SourceSection.vue 内部（仅 source 组用）
- **onManualModelChange / watch modelMode**：移到 ModelToggleSection.vue 或 DisplaySection.vue（取决于 modelMode 属于哪个组的职责）。实际 modelMode 在 forecast 组的下拉里选，所以移到 ForecastSection.vue

---

### 第二批：index.vue（852行 → ~300行）

**风险：中**。训练编排和生命周期有时序依赖，搬迁需小心。

#### 拆分方案

```
composables/
  useInsightActions.ts        (现有，+120行：吸收 runTraining 逻辑)
  useInsightComputed.ts       (现有，+30行：吸收 Hero 区域 computed)
  useInsightLifecycle.ts      (新建，~150行：onMounted/onActivated 逻辑)
index.vue                     (~300行：模板 + 事件绑定 + 生命周期调用)
```

#### 具体搬迁

**1. runTraining() → useInsightActions.ts**

当前 `index.vue` L544-740 的 `runTraining` 函数整体搬入 `useInsightActions.ts`，暴露为 `actionsModule.runTraining()`。

搬迁内容：
- 参数构建（model_mode/history_window/horizon/seasonal_period/seasonal_model/backcast_targets/model_params/country_models）
- `getMarketInsightReport()` 调用
- 心跳轮询 `training-progress`
- `beforeunload` 守卫
- 结果赋值（store.summary/forecastInterval/backcastRows/...）
- `refreshCharts()` 调用
- 错误处理

`index.vue` 只保留：
```ts
const onTrainClick = () => actionsModule.runTraining()
```

**2. Hero computed → useInsightComputed.ts**

当前 `index.vue` L358 解构的 `forecastDelta / absoluteForecastChangeRatio / executiveSummary / topCountryForecasts` 全部移入 `useInsightComputed.ts`。

这些纯计算函数本就该在 computed 模块里。

**3. onMounted/onActivated → useInsightLifecycle.ts**

当前 `index.vue` L362-496 的 `onMounted` 和 L449-496 的 `onActivated` 搬入新建 `useInsightLifecycle.ts`。

```ts
// useInsightLifecycle.ts
export function useInsightLifecycle(deps: {
  store: ReturnType<typeof useMarketInsightStore>
  actionsModule: ReturnType<typeof useInsightActions>
}) {
  onMounted(async () => { ... })
  onActivated(async () => { ... })
}
```

`index.vue` 只保留：
```ts
useInsightLifecycle({ store, actionsModule })
```

**4. onSettingsSaved 留在 index.vue**

`onSettingsSaved` 是设置面板 `@saved` 事件的处理器，涉及 `loadInsightCache` + `refreshCharts` + 条件判断，逻辑不长（~40行），留在 index.vue 作为事件绑定层。

#### 搬迁后 index.vue 职责

- 模板：Hero + Tab 切换 + 3个 Tab 组件 + SettingsPanel + 版本管理 Drawer
- 事件绑定：`onTrainClick` / `onSettingsSaved` / `onVersionChange`
- 生命周期调用：`useInsightLifecycle({ store, actionsModule })`
- 少量本组件独有的 computed（如果有）

---

### 第三批：useInsightCharts.ts（1153行 → ~400行 + 3个模块）

**风险：中**。图表之间有 `dualChartSyncLock` 联动。

#### 拆分方案

```
composables/
  useInsightCharts.ts              (~400行，壳：refreshCharts 编排 + chart refs)
  charts/
    useCombinedChart.ts            (~350行，进口量走势图)
    useCountryShareChart.ts        (~250行，国别份额图)
    useSeasonalChart.ts            (~200行，季节分解图)
```

#### 依赖分析

- `combinedChartRef / countryShareChartRef / seasonalChartRef` — template ref，留在壳里，通过参数传给子模块
- `dualChartSyncLock / syncDualChartZoom / bindDualChartSync` — combined 和 countryShare 之间的缩放联动，留在壳里
- `chartUpdateDigest` — computed，触发3个图表更新，留在壳里
- `hasCountrySeriesData / computeMaxForecastMonth / filterByHistoryWindow` — 纯工具函数，可抽到 `charts/utils.ts`
- `buildSeriesTimeline / buildLineTriplet` — combined 图专用，移入 `useCombinedChart.ts`
- `buildCombinedChartOption` — 移入 `useCombinedChart.ts`
- `buildCountryShareChartOption` — 移入 `useCountryShareChart.ts`
- `buildSeasonalChartOption` — 移入 `useSeasonalChart.ts`
- `refreshCharts` — 留在壳里，调3个子模块的 update 方法

---

### 第四批：useDiagnosticCharts.ts（1119行 → ~100行壳 + 纯函数模块）

**风险：低**。当前文件大部分是纯 option 构建函数，无状态依赖。

#### 拆分方案

```
composables/
  useDiagnosticCharts.ts           (~100行，壳：chart refs + update 编排)
  charts/
    diagnosticOptions.ts           (~400行，纯函数：buildQQPlotOption / buildResidualPlotOption / ...)
    diagnosticUtils.ts             (~100行，纯函数：normalQuantile / buildHistogramData / ...)
```

把所有 `build*Option` 函数移到 `diagnosticOptions.ts`（纯函数，入参是数据，返回 EChartsOption），`useDiagnosticCharts.ts` 只管 ref 管理、resize、update 时机。

---

## 四、执行计划

| 批次 | 目标 | 预计改动量 | 验证方式 |
|------|------|-----------|----------|
| 1 | InsightSettingsPanel.vue → 9子组件+壳 | 1769行拆成10文件 | vue-tsc + 手动点每组设置 |
| 2 | index.vue → runTraining/actions + lifecycle/computed | 852行减到~300行 | vue-tsc + 训练+刷新+切模型 |
| 3 | useInsightCharts.ts → 3图表模块 | 1153行拆成4文件 | vue-tsc + 3个图表渲染验证 |
| 4 | useDiagnosticCharts.ts → 纯函数+壳 | 1119行拆成3文件 | vue-tsc + 诊断Tab图表验证 |

每批完成后：
1. `npx vue-tsc --noEmit` 零错误
2. `git commit` 单独一个 commit
3. 手动验证对应功能

## 五、不拆的

- **FactorAnalysisPanel.vue（644行）** — 内聚性强，独立使用，暂不拆
- **FeatureColumnTreeSelect.vue（604行）** — 树形选择器组件，内聚性强，不拆
- **useInsightActions.ts（707行→830行）** — 吸收 runTraining 后约830行，但都是同一职责域（页面动作编排），不拆
