# ANALOG_EVENTS 硬编码重构设计文档

> **作者**: 高见远 (Gao) — 架构师  
> **日期**: 2026-07-15  
> **状态**: 设计评审中  
> **影响范围**: 前端 `src/utils/cattle-global/climate-aggregator.ts` + `AnalogSection.vue`

---

## 1. 当前问题分析

### 1.1 ANALOG_EVENTS 现状

`src/utils/cattle-global/climate-aggregator.ts:1261-1317` 中定义了一个硬编码的常量数组 `ANALOG_EVENTS`，包含 5 个历史 ENSO/IOD 事件：

```ts
const ANALOG_EVENTS: AnalogEvent[] = [
  { year: 1997, label: '1997-98 超强厄尔尼诺', ensoType: 'El Niño', oniPeak: 2.4, ... },
  { year: 2015, label: '2015-16 超强厄尔尼诺', ensoType: 'El Niño', oniPeak: 2.6, ... },
  { year: 2023, label: '2023-24 强厄尔尼诺',   ensoType: 'El Niño', oniPeak: 2.0, ... },
  { year: 2019, label: '2019-20 弱厄尔尼诺+正IOD', ... },
  { year: 2014, label: '2014-15 弱厄尔尼诺',   ensoType: 'El Niño', oniPeak: 0.7, ... }
]
```

每条记录的 `AnalogEvent` 接口包含：

```ts
interface AnalogEvent {
  year: number // 事件发生年份
  label: string // 人类可读标签
  ensoType: 'El Niño' | 'La Niña'
  oniPeak: number // ONI 峰值
  oniPeakMonth: string // 峰值月份 "1997-11"
  iodType: 'Positive' | 'Negative' | 'Neutral'
  dmiPeak: number // DMI 峰值
  mjoMeanAmplitude: number // MJO 平均振幅
  impactSummary: string // 人类可读的影响描述
}
```

### 1.2 问题清单

| 问题 | 严重程度 | 说明 |
| --- | --- | --- |
| **硬编码数值与数据库脱节** | 高 | `oniPeak`, `dmiPeak`, `mjoMeanAmplitude` 是手动填入的"领域专家标注值"，与 `cattle_climate.db` 中的 `oni`/`iod`/`iod_weekly`/`omi_daily` 表实际数据不一致 |
| **缺少 SOI/PDO 真实值** | 高 | `AnalogEvent` 接口中没有 `soiPeak` 和 `pdoPeak` 字段。`computeAnalogMatches()` (行 1345) 在计算 SOI 距离时，用硬编码代理值 `ensoType === 'El Niño' ? -1.5 : 1.5` 代替真实历史 SOI 值 |
| **缺少 PDO 真实值** | 高 | `computeHistoricalAnalogs()` (行 1394-1395) 用硬编码代理值 `pdoValue: m.event.ensoType === 'El Niño' ? 1.2 : -0.8` 代替真实 PDO 值 |
| **事件库不完整** | 中 | 只有 5 个厄尔尼诺事件，完全没有拉尼娜事件（2010-11, 2020-22 等）。所有事件的 `ensoType` 都是 `'El Niño'` |
| **无自动发现机制** | 中 | 新增历史事件需要人工修改源代码，无法从数据中自动识别重大 ENSO/IOD 事件 |
| **`computeHistoricalAnalogs` 无人调用** | 低 | 该函数定义了 `HistoricalAnalog` 接口并实现，但通过 grep 搜索整个 `src/` 目录，无任何文件引用它（仅定义和导出） |

### 1.3 硬编码数值与数据库实际值对比

| 事件    | 硬编码 oniPeak | 数据库 oni 表应有值 | 硬编码 dmiPeak | 数据库 iod 表应有值 |
| ------- | -------------- | ------------------- | -------------- | ------------------- |
| 1997-98 | 2.4            | ≈2.4 (NDJ 1997)     | 1.6            | ≈1.5~1.8            |
| 2015-16 | 2.6            | ≈2.6 (OND 2015)     | 1.2            | ≈1.0~1.4            |
| 2023-24 | 2.0            | ≈2.0 (OND 2023)     | 1.9            | ≈1.7~2.0            |
| 2019-20 | 0.6            | ≈0.5~0.6            | 2.1            | ≈2.0~2.2            |
| 2014-15 | 0.7            | ≈0.7                | 0.3            | ≈0.2~0.4            |

数据库中有完整的时间序列数据，完全可以用算法自动提取峰值，无需人工标注。

---

## 2. 重构方案

### 2.1 核心思想

**ANALOG_EVENTS 应保留元数据部分（label, impactSummary），去掉数值部分（oniPeak, dmiPeak, mjoMeanAmplitude）。数值部分改为从 ClimateData 时间序列中实时提取。**

### 2.2 ANALOG_EVENTS 保留什么、去掉什么

**保留**（领域知识，无法从数据中推断）：

- `year` — 事件标识
- `label` — 人类可读标签，如 "1997-98 超强厄尔尼诺"
- `ensoType` — ENSO 类型标签（仍可为算法提供约束方向）
- `impactSummary` — 影响描述文本

**去掉**（可从数据库时间序列计算）：

- `oniPeak` — 改为从 `ClimateData.oni` 中按事件年份窗口提取
- `oniPeakMonth` — 同上，自动记录峰值所在月份
- `dmiPeak` — 改为从 `ClimateData.iod` / `ClimateData.iodWeekly` 中提取
- `mjoMeanAmplitude` — 改为从 `ClimateData.mjoRmm` 中按窗口计算平均振幅

**新增**（填补空缺）：

- `soiPeak` — 从 `ClimateData.soi` 中提取事件窗口内的 SOI 极值
- `pdoPeak` — 从 `ClimateData.pdo` 中提取事件窗口内的 PDO 均值/极值

### 2.3 新 AnalogEvent 接口设计

```ts
/** 历史气候事件（元数据层） */
interface AnalogEventMeta {
  year: number
  label: string
  ensoType: 'El Niño' | 'La Niña'
  /** 事件窗口：[开始年, 结束年] 例如 [1997, 1998] */
  window: [number, number]
  /** 影响描述（领域知识） */
  impactSummary: string
}

/** 从时间序列中计算的事件数值特征 */
interface AnalogEventFeatures {
  oniPeak: number
  oniPeakMonth: string
  soiPeak: number // 新增
  dmiPeak: number
  pdoPeak: number // 新增
  mjoMeanAmplitude: number
}

/** 完整的历史事件（元数据 + 计算特征） */
interface AnalogEvent extends AnalogEventMeta, AnalogEventFeatures {}
```

### 2.4 事件窗口约定

| 事件                      | window       |
| ------------------------- | ------------ |
| 1997-98 厄尔尼诺          | [1997, 1998] |
| 2015-16 厄尔尼诺          | [2015, 2016] |
| 2023-24 厄尔尼诺          | [2023, 2024] |
| 2019-20 弱厄尔尼诺+正IOD  | [2019, 2020] |
| 2014-15 弱厄尔尼诺        | [2014, 2015] |
| 2010-11 强拉尼娜 (新增)   | [2010, 2011] |
| 2020-22 三重拉尼娜 (新增) | [2020, 2022] |

---

## 3. computeAnalogMatches 的新实现思路

### 3.1 现有实现（行 1324-1363）

```
当前特征向量 = [currentOni, currentSoi/10, currentDmi, currentMjoAmp]
对每个 ANALOG_EVENTS:
  距离 = sqrt(
    ((currentOni - event.oniPeak) / 2.5)^2 +
    ((currentSoi/10 - 硬编码SOI代理) / 3.0)^2 +
    ((currentDmi - event.dmiPeak) / 2.0)^2 +
    ((currentMjoAmp - event.mjoMeanAmplitude) / 1.5)^2
  )
取 Top3 最近距离 → AnalogMatch[]
```

### 3.2 新实现思路

**第一步：从 ClimateData 中为每个 ANALOG_EVENT_META 提取特征**

```ts
function extractEventFeatures(
  meta: AnalogEventMeta,
  data: ClimateData
): AnalogEventFeatures {
  // ONI 峰值：在 [window.start, window.end] 内找 |oni.value| 最大值
  const oniInWindow = data.oni.filter(p => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= meta.window[0] && y <= meta.window[1]
  })
  const oniPeak = oniInWindow.reduce((max, p) =>
    Math.abs(p.value) > Math.abs(max.value) ? p : max
  , oniInWindow[0])

  // SOI 峰值：同上
  const soiPeak = /* 类似逻辑，找绝对值最大 */

  // DMI 峰值：优先用 iodWeekly，fallback iod
  const dmiPeak = /* 类似逻辑 */

  // PDO 峰值：窗口内均值（PDO 变化慢，用均值比极值更合理）
  const pdoInWindow = data.pdo.filter(/* window */)
  const pdoPeak = avg(pdoInWindow.map(p => p.value))

  // MJO 平均振幅：窗口内 mjoRmm 振幅均值
  const mjoInWindow = data.mjoRmm.filter(/* window */)
  const mjoMeanAmplitude = avg(mjoInWindow.map(p => p.amplitude))

  return { oniPeak, oniPeakMonth, soiPeak, dmiPeak, pdoPeak, mjoMeanAmplitude }
}
```

**第二步：欧式距离匹配（逻辑不变，但特征向量扩展为 5 维）**

```
特征向量 = [ONI, SOI, DMI, PDO, MJO]
归一化参数不变（新增 PDO scale ≈ 2.0）
```

**第三步：可缓存计算结果**

`extractEventFeatures` 结果可以缓存在模块级变量中，避免每次 `computeAnalogMatches(data)` 调用时重复计算——因为历史事件的特征值是固定的，不随当前 `data` 变化。

### 3.3 新增拉尼娜事件

建议在重构时同时扩充事件库，增加至少 2 个拉尼娜事件：

| 年份 | 标签               | ensoType | window       |
| ---- | ------------------ | -------- | ------------ |
| 2010 | 2010-11 强拉尼娜   | La Niña  | [2010, 2011] |
| 2020 | 2020-22 三重拉尼娜 | La Niña  | [2020, 2022] |

---

## 4. 前端组件需要改什么

### 4.1 AnalogSection.vue

**文件**: `src/views/market-analysis/cattle-global/components/climate/AnalogSection.vue`

**当前状态**: 通过 `computeAnalogMatches(data)` 获取匹配结果，展示 ONI/IOD/MJO 三列指标。

**需要改**:

1. **模板**: 在 `analog-card__metrics` 中新增 SOI 和 PDO 指标显示行（从 3 列变 5 列），当前只展示了 ONI/IOD/MJO
2. **无需改计算逻辑调用** — `computeAnalogMatches` 签名不变，返回类型 `AnalogMatch[]` 不变

**改动量评估**: 轻微（模板加 2 个 metric card，样式 grid 从 `repeat(3, 1fr)` 改 `repeat(5, 1fr)`）

### 4.2 其他气候组件

**EnsoPhaseCard.vue / IodPhaseCard.vue / MjoPhaseCard.vue / PdoAmoLabel.vue** 等组件 **不需要修改**。它们使用 `computeEnsoDiagnosis` / `computeIodDiagnosis` / `computeMjoDiagnosis` / `computePdoAmoDiagnosis` 等诊断函数，与 ANALOG_EVENTS 无依赖关系。

### 4.3 computeHistoricalAnalogs（可删除）

`computeHistoricalAnalogs` 函数（行 1381-1399）及其返回的 `HistoricalAnalog` 接口在整个 `src/` 目录中没有任何引用，建议在本次重构中一并删除，减少维护负担。

---

## 5. 文件变更清单

| 文件路径 | 变更类型 | 说明 |
| --- | --- | --- |
| `src/utils/cattle-global/climate-aggregator.ts` | **修改** | 主要变更文件 |
| ├─ 行 1238-1248 | 修改 | `AnalogEvent` 接口拆分：`AnalogEventMeta` + `AnalogEventFeatures` |
| ├─ 行 1250-1254 | 修改 | `AnalogMatch` 接口保持，新增 soiPeak/pdoPeak 字段 |
| ├─ 行 1261-1317 | 修改 | `ANALOG_EVENTS` → `ANALOG_EVENT_META`，只保留元数据，去掉数值字段 |
| ├─ 行 1317+ | 新增 | 新增 `ANALOG_EVENT_META` 数组，增加拉尼娜事件 (2010, 2020) |
| ├─ 行 1317+ | 新增 | 新增 `extractEventFeatures(meta, data)` 函数 |
| ├─ 行 1317+ | 新增 | 新增 `buildAnalogEvents(data)` 函数：`ANALOG_EVENT_META.map(m => ({...m, ...extractEventFeatures(m, data)}))` |
| ├─ 行 1324-1363 | 修改 | `computeAnalogMatches` 调用 `buildAnalogEvents(data)` 替代直接使用 `ANALOG_EVENTS`；特征向量从 4 维扩展到 5 维 |
| ├─ 行 1381-1399 | **删除** | `computeHistoricalAnalogs` 和 `HistoricalAnalog` 接口（无引用） |
| `src/views/market-analysis/cattle-global/components/climate/AnalogSection.vue` | **修改** | 模板新增 SOI 和 PDO 指标展示列 |
| `src/types/cattle-global.ts` | **无需修改** | `AnalogEvent` 等类型在 `climate-aggregator.ts` 中定义和导出，不在类型文件中 |

**总计**: 2 个文件修改，约 100-150 行变更（含删除）。

---

## 6. 实现顺序（有序步骤）

### Step 1: 定义新类型接口

- 在 `climate-aggregator.ts` 中新增 `AnalogEventMeta` 和 `AnalogEventFeatures` 接口
- 保持 `AnalogEvent` 作为两者的交叉类型 (`AnalogEventMeta & AnalogEventFeatures`)
- 保留 `AnalogMatch` 不变

### Step 2: 实现特征提取函数

- 实现 `extractEventFeatures(meta: AnalogEventMeta, data: ClimateData): AnalogEventFeatures`
- 从 `data.oni` 提取 `oniPeak` 和 `oniPeakMonth`（窗口内绝对值最大者）
- 从 `data.soi` 提取 `soiPeak`（窗口内绝对值最大者）
- 从 `data.iodWeekly`（优先）或 `data.iod`（fallback）提取 `dmiPeak`
- 从 `data.pdo` 提取 `pdoPeak`（窗口内均值）
- 从 `data.mjoRmm` 提取 `mjoMeanAmplitude`（窗口内振幅均值）

### Step 3: 重构 ANALOG_EVENTS → ANALOG_EVENT_META

- 将原 `ANALOG_EVENTS` 数组重命名为 `ANALOG_EVENT_META`
- 每个元素去掉 `oniPeak`, `oniPeakMonth`, `iodType`, `dmiPeak`, `mjoMeanAmplitude` 字段
- 新增 `window: [number, number]` 字段
- 新增拉尼娜事件 (2010-11, 2020-22)
- 实现 `buildAnalogEvents(data)` 函数

### Step 4: 修改 computeAnalogMatches

- 调用 `buildAnalogEvents(data)` 获取完整事件列表
- 将特征向量从 4 维 `[ONI, SOI代理, DMI, MJO]` 扩展为 5 维 `[ONI, SOI真实, DMI, PDO真实, MJO]`
- 删除硬编码的 SOI 代理逻辑（`ensoType === 'El Niño' ? -1.5 : 1.5`）
- 新增 PDO 归一化参数 `pdoScale ≈ 2.0`

### Step 5: 删除 computeHistoricalAnalogs

- 删除 `computeHistoricalAnalogs` 函数（行 1381-1399）
- 删除 `HistoricalAnalog` 接口（行 1369-1379）
- 检查所有 import/export 确保无残留引用

### Step 6: 修改 AnalogSection.vue 模板

- 在 `analog-card__metrics` 中新增 SOI 和 PDO 两列
- CSS grid 从 `repeat(3, 1fr)` 改为 `repeat(5, 1fr)`
- 响应式断点也相应调整

### Step 7: 验证

- 确保 `computeAnalogMatches` 对当前数据返回合理结果（距离计算正确）
- 确保 Top3 匹配中包含厄尔尼诺和拉尼娜事件（而不是全是同一类型）
- 确保新增的拉尼娜事件在拉尼娜年份能被匹配到
- 确认 `computeHistoricalAnalogs` 删除后编译通过

---

## 7. 风险评估

| 风险 | 概率 | 影响 | 缓解措施 |
| --- | --- | --- | --- |
| 窗口内数据缺失（如 MJO 数据 1974 年才开始） | 中 | 特征提取失败 | `extractEventFeatures` 中对每个数据源做 fallback（无数据则用 0） |
| 新旧 oniPeak 数值偏差 | 低 | 距离计算结果变化 | 可接受——新值是数据库真实值，偏差本身就是重构目的 |
| 新增拉尼娜事件改变 Top3 排名 | 中 | 前端显示内容变化 | 预期行为——当前只有厄尔尼诺事件本身就是 bug |

---

## 8. 附录：数据库表与 ClimateData 字段映射

| 数据库表 (cattle_climate.db) | ClimateData 字段 | 用于提取 |
| --- | --- | --- |
| `oni` (season, year, anom) | `oni: ClimatePoint[]` | oniPeak, oniPeakMonth |
| `soi` (year, month, soi) | `soi: ClimatePoint[]` | soiPeak |
| `iod` (year, month, value) | `iod: ClimatePoint[]` | dmiPeak (fallback) |
| `iod_weekly` (year, month, day, value) | `iodWeekly: ClimatePoint[]` | dmiPeak (优先) |
| `pdo` (year, month, value) | `pdo: ClimatePoint[]` | pdoPeak |
| `omi_daily` (year, month, day, omi1, omi2, amplitude) | `mjoRmm: MjoRmmPoint[]` | mjoMeanAmplitude |

所有数据均已通过 `aggregateClimateData()` 加载到 `ClimateData` 中，无需新增后端 API 或数据采集。
