/**
 * 历史相似年（历史事件对比器）：特征抽取 + 事件库 + 相似度匹配
 *
 * 从 climate/climate-signals.ts（1063 行单体）按气候指数主题拆分而来。
 * 原文件退化为 barrel，对外 API 完全不变。
 */

import type { ClimateData } from '@/types/cattle-global'
import { computeEnsoDiagnosis } from './enso'
import { computeIodDiagnosis, computePdoAmoDiagnosis } from './iod-pdoamo'
import { computeMjoDiagnosis } from './mjo'

// ═══════════════════════════════════════════════════════════════════════════════
// 历史事件对比器
// ═══════════════════════════════════════════════════════════════════════════════

/** 历史气候事件元数据（领域知识，无法从数据推断） */
export interface AnalogEventMeta {
  year: number
  label: string // "1997-98 超强厄尔尼诺"
  ensoType: 'El Niño' | 'La Niña'
  /** 事件窗口：[开始年, 结束年] */
  window: [number, number]
  /** 影响描述（领域知识） */
  impactSummary: string
}

/** 从时间序列中计算的事件数值特征 */
export interface AnalogEventFeatures {
  oniPeak: number
  oniPeakMonth: string
  soiPeak: number
  dmiPeak: number
  pdoPeak: number
  mjoMeanAmplitude: number
}

/** 完整的历史事件（元数据 + 计算特征） */
export interface AnalogEvent extends AnalogEventMeta, AnalogEventFeatures {}

export interface AnalogMatch {
  event: AnalogEvent
  distance: number // 欧式距离
  rank: 1 | 2 | 3
}

/**
 * 历史基准事件元数据库 — 领域专家标注的重大 ENSO/IOD 事件
 * 只保留领域知识（label, impactSummary, ensoType），数值特征从 ClimateData 实时提取。
 *
 * ⚠️ 维护提醒：每季度需检查是否有新的重大 ENSO 事件需加入此列表。
 * 事件窗口应为 [startYear, endYear]，endYear 不得超过当前年份-1（未结束事件不纳入）。
 * 新增历史事件在此添加即可自动纳入匹配池。
 *
 * TODO: 未来考虑将事件库移至后端数据库，通过 API 动态加载，避免前端硬编码。
 */
const ANALOG_EVENT_META: AnalogEventMeta[] = [
  {
    year: 1997,
    label: '1997-98 超强厄尔尼诺',
    ensoType: 'El Niño',
    window: [1997, 1998],
    impactSummary: '澳洲东部大旱、巴西中南部干旱、阿根廷洪水。全球牛肉减产约3%，澳洲存栏下降5%。'
  },
  {
    year: 2015,
    label: '2015-16 超强厄尔尼诺',
    ensoType: 'El Niño',
    window: [2015, 2016],
    impactSummary: '澳洲南部极端干旱、巴西南部降水偏少。澳洲牛肉出口增12%（去库存），巴西减产2%。'
  },
  {
    year: 2023,
    label: '2023-24 强厄尔尼诺',
    ensoType: 'El Niño',
    window: [2023, 2024],
    impactSummary: '澳洲北部干旱、阿根廷降水偏多。全球牛肉价格涨15%，澳洲存栏降至20年低点。'
  },
  {
    year: 2019,
    label: '2019-20 弱厄尔尼诺+正IOD',
    ensoType: 'El Niño',
    window: [2019, 2020],
    impactSummary: '正IOD主导，澳洲史上最严重山火季。澳洲牛肉减产4%，出口降8%。'
  },
  {
    year: 2014,
    label: '2014-15 弱厄尔尼诺',
    ensoType: 'El Niño',
    window: [2014, 2015],
    impactSummary: '弱事件，澳洲降水接近正常。牛肉产量稳定，价格窄幅波动。'
  },
  {
    year: 2010,
    label: '2010-11 强拉尼娜',
    ensoType: 'La Niña',
    window: [2010, 2011],
    impactSummary: '澳洲/阿根廷降水偏多，牧草丰产。澳洲牛肉产量增5%，出口增8%。巴西北部偏湿。'
  },
  {
    year: 2020,
    label: '2020-22 三重拉尼娜',
    ensoType: 'La Niña',
    window: [2020, 2022],
    impactSummary:
      '罕见三重拉尼娜，澳洲牧草持续丰产。全球牛肉供应宽松，价格承压。阿根廷干旱（2022-23转折）。'
  }
]

/**
 * 从 ClimateData 时间序列中为历史事件提取数值特征
 */
function extractEventFeatures(meta: AnalogEventMeta, data: ClimateData): AnalogEventFeatures {
  const [startY, endY] = meta.window

  // ONI 峰值：在窗口内找 |value| 最大者
  const oniInWindow = data.oni.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const oniPeakPt =
    oniInWindow.length > 0
      ? oniInWindow.reduce((max, p) => (Math.abs(p.value) > Math.abs(max.value) ? p : max))
      : null

  // SOI 峰值：窗口内找 |value| 最大者
  const soiInWindow = data.soi.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const soiPeakPt =
    soiInWindow.length > 0
      ? soiInWindow.reduce((max, p) => (Math.abs(p.value) > Math.abs(max.value) ? p : max))
      : null

  // DMI 峰值：优先 iodWeekly，fallback iod，窗口内找 |value| 最大者
  const iodSrc = data.iodWeekly.length > 0 ? data.iodWeekly : data.iod
  const iodInWindow = iodSrc.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const dmiPeakPt =
    iodInWindow.length > 0
      ? iodInWindow.reduce((max, p) => (Math.abs(p.value) > Math.abs(max.value) ? p : max))
      : null

  // PDO 峰值：窗口内均值（PDO 变化慢，用均值比极值更合理）
  const pdoInWindow = data.pdo.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const pdoPeak =
    pdoInWindow.length > 0
      ? pdoInWindow.reduce((sum, p) => sum + p.value, 0) / pdoInWindow.length
      : 0

  // MJO 平均振幅：窗口内 mjoRmm 振幅均值
  const mjoInWindow = data.mjoRmm.filter((p) => {
    const y = parseInt(p.date.slice(0, 4))
    return y >= startY && y <= endY
  })
  const mjoMeanAmplitude =
    mjoInWindow.length > 0
      ? mjoInWindow.reduce((sum, p) => sum + p.amplitude, 0) / mjoInWindow.length
      : 0

  return {
    oniPeak: oniPeakPt ? oniPeakPt.value : 0,
    oniPeakMonth: oniPeakPt ? oniPeakPt.date : '',
    soiPeak: soiPeakPt ? soiPeakPt.value : 0,
    dmiPeak: dmiPeakPt ? dmiPeakPt.value : 0,
    pdoPeak,
    mjoMeanAmplitude
  }
}

/**
 * 从元数据构建完整 AnalogEvent 列表（元数据 + 实时提取的数值特征）
 */
function buildAnalogEvents(data: ClimateData): AnalogEvent[] {
  return ANALOG_EVENT_META.map((meta) => ({
    ...meta,
    ...extractEventFeatures(meta, data)
  }))
}

/**
 * 历史事件对比器
 * 计算当前气候状态与7个历史案例的欧式距离，返回Top3最相似事件。
 * 特征向量：[ONI归一化, SOI归一化, DMI归一化, PDO归一化, MJO振幅归一化]
 */
export function computeAnalogMatches(data: ClimateData): AnalogMatch[] {
  const enso = computeEnsoDiagnosis(data)
  const iod = computeIodDiagnosis(data)
  const mjo = computeMjoDiagnosis(data)
  const pdo = computePdoAmoDiagnosis(data)

  if (!enso || !mjo) return []

  // 从 ClimateData 实时提取历史事件特征
  const analogEvents = buildAnalogEvents(data)

  // 当前特征向量
  const currentOni = enso.oniValue
  const currentSoi = enso.soiValue / 10 // SOI 范围 ~±30，归一化到 ~±3
  const currentDmi = iod?.dmiValue ?? 0
  const currentPdo = pdo ? pdo.pdoValue / 10 : 0 // PDO 范围 ~±20，归一化到 ~±2
  const currentMjoAmp = mjo.amplitude

  // 归一化参数（基于典型值范围）
  const oniScale = 2.5 // ONI 范围 ~±2.5
  const soiScale = 3.0 // SOI/10 范围 ~±3
  const dmiScale = 2.0 // DMI 范围 ~±2
  const pdoScale = 2.0 // PDO/10 范围 ~±2
  const mjoScale = 1.5 // MJO 振幅范围 ~0-2

  const distances = analogEvents.map((event) => {
    const dOni = (currentOni - event.oniPeak) / oniScale
    const dSoi = (currentSoi - event.soiPeak / 10) / soiScale
    const dDmi = (currentDmi - event.dmiPeak) / dmiScale
    const dPdo = (currentPdo - event.pdoPeak / 10) / pdoScale
    const dMjo = (currentMjoAmp - event.mjoMeanAmplitude) / mjoScale

    return {
      event,
      distance: Math.sqrt(dOni * dOni + dSoi * dSoi + dDmi * dDmi + dPdo * dPdo + dMjo * dMjo),
      rank: 0 as AnalogMatch['rank']
    }
  })

  distances.sort((a, b) => a.distance - b.distance)

  return distances.slice(0, 3).map((d, i) => ({
    event: d.event,
    distance: d.distance,
    rank: (i + 1) as AnalogMatch['rank']
  }))
}
