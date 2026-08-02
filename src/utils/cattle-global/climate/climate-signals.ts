/**
 * climate-signals.ts — 气候信号诊断模块
 * =======================================
 * 从 climate-aggregator.ts 拆分而来。
 * 包含 ENSO / IOD / PDO/AMO / MJO 诊断、叠加态诊断、综合判断、遥相关诊断、
 * 历史事件对比器。
 */

import type {
  ClimateData,
  ClimateEffect,
  ClimateJudgment,
  EnsoDiagnosis,
  SuperpositionDiagnosis,
  SuperpositionKey,
  TeleconnectionDiagnosis
} from '@/types/cattle-global'

// ═══════════════════════════════════════════════════════════════════════════════
// ENSO 诊断
// ═══════════════════════════════════════════════════════════════════════════════

/**
 * ENSO 状态诊断：ONI/SOI/MEI 三项交叉验证 + BOM 标准判定。
 *
 * NOAA 标准：
 *   - ONI ≥ +0.5℃ 持续 ≥ 5 季度 → El Niño
 *   - ONI ≤ -0.5℃ 持续 ≥ 5 季度 → La Niña
 *   - 否则 Neutral
 *   - 强度：|ONI| 0.5~1.0→Weak, 1.0~1.5→Moderate, 1.5~2.0→Strong, ≥2.0→Very Strong, ≥2.5→Super
 *
 * BOM 标准：Relative Niño-3.4 ≥ +0.8℃ → El Niño; ≤ -0.8℃ → La Niña
 *
 * 一致性验证：NOAA 和 BOM 一致 → consistent；一方 Neutral 一方有相位 → divergent；都是 Neutral → neutral
 */
export function computeEnsoDiagnosis(data: ClimateData): EnsoDiagnosis {
  // ── 取最新值 ──
  const oniArr = data.oni ?? []
  const roniArr = data.roni ?? []
  const soiArr = data.soi ?? []
  const meiArr = data.mei ?? []
  const ninoSstAnomArr = data.ninoSstAnom ?? []
  const nino34BomArr = data.nino34Bom ?? []

  const latestOni = oniArr.length > 0 ? oniArr[oniArr.length - 1].value : 0
  const latestRoni = roniArr.length > 0 ? roniArr[roniArr.length - 1].value : 0
  const latestSoi = soiArr.length > 0 ? soiArr[soiArr.length - 1].value : 0
  const latestMei = meiArr.length > 0 ? meiArr[meiArr.length - 1].value : 0
  const latestNino34Anom =
    ninoSstAnomArr.length > 0 ? ninoSstAnomArr[ninoSstAnomArr.length - 1].nino34 : 0
  const latestNino34Bom = nino34BomArr.length > 0 ? nino34BomArr[nino34BomArr.length - 1].value : 0

  // ── NOAA 标准：连续季度 ONI 判定 ──
  const oniThreshold = 0.5
  let noaaPhase: 'El Niño' | 'La Niña' | 'Neutral' = 'Neutral'
  let oniQuarters = 0

  if (oniArr.length > 0) {
    const lastOni = latestOni
    if (lastOni >= oniThreshold) {
      // 检查连续 El Niño 季度数
      for (let i = oniArr.length - 1; i >= 0; i--) {
        if (oniArr[i].value >= oniThreshold) {
          oniQuarters++
        } else {
          break
        }
      }
      if (oniQuarters >= 5) {
        noaaPhase = 'El Niño'
      }
    } else if (lastOni <= -oniThreshold) {
      for (let i = oniArr.length - 1; i >= 0; i--) {
        if (oniArr[i].value <= -oniThreshold) {
          oniQuarters++
        } else {
          break
        }
      }
      if (oniQuarters >= 5) {
        noaaPhase = 'La Niña'
      }
    }
  }

  // ── RONI 连续季度计数（与 ONI 相同阈值，用于交叉验证）──
  let roniQuarters = 0
  if (roniArr.length > 0) {
    if (latestRoni >= oniThreshold) {
      for (let i = roniArr.length - 1; i >= 0; i--) {
        if (roniArr[i].value >= oniThreshold) {
          roniQuarters++
        } else {
          break
        }
      }
    } else if (latestRoni <= -oniThreshold) {
      for (let i = roniArr.length - 1; i >= 0; i--) {
        if (roniArr[i].value <= -oniThreshold) {
          roniQuarters++
        } else {
          break
        }
      }
    }
  }

  // ── NOAA 强度判定 ──
  let strength: EnsoDiagnosis['strength'] = ''
  if (noaaPhase !== 'Neutral') {
    const absOni = Math.abs(latestOni)
    if (absOni >= 2.5) {
      strength = 'Super'
    } else if (absOni >= 2.0) {
      strength = 'Very Strong'
    } else if (absOni >= 1.5) {
      strength = 'Strong'
    } else if (absOni >= 1.0) {
      strength = 'Moderate'
    } else {
      strength = 'Weak'
    }
  }

  // ── BOM 标准判定 ──
  const bomThreshold = 0.8
  let bomPhase: 'El Niño' | 'La Niña' | 'Neutral' = 'Neutral'
  if (latestNino34Bom >= bomThreshold) {
    bomPhase = 'El Niño'
  } else if (latestNino34Bom <= -bomThreshold) {
    bomPhase = 'La Niña'
  }

  // ── 一致性验证 ──
  let verification: EnsoDiagnosis['verification']
  if (noaaPhase === 'Neutral' && bomPhase === 'Neutral') {
    verification = 'neutral'
  } else if (noaaPhase === bomPhase) {
    verification = 'consistent'
  } else if (noaaPhase === 'Neutral' || bomPhase === 'Neutral') {
    verification = 'divergent'
  } else {
    verification = 'divergent'
  }

  // ── 辅助验证：SOI + MEI 方向 ──
  // SOI 阈值 ±7：澳大利亚 BOM 官方标准（NOAA 使用 ±8，此处取 BOM 标准以保持与 BOM ENSO 判定一致）
  const soiSupport = latestSoi < -7 ? 'El Niño' : latestSoi > 7 ? 'La Niña' : null
  const meiSupport = latestMei > 0.5 ? 'El Niño' : latestMei < -0.5 ? 'La Niña' : null

  // ── 中文诊断摘要 ──
  function buildSummary(): string {
    if (noaaPhase === 'Neutral') {
      let s = '当前 ENSO 处于中性状态'
      if (soiSupport) {
        s += `，但 SOI=${latestSoi.toFixed(1)} 偏${
          soiSupport === 'El Niño' ? '厄尔尼诺' : '拉尼娜'
        }方向`
      }
      if (meiSupport) {
        s += `，MEI=${latestMei.toFixed(2)} 偏${
          meiSupport === 'El Niño' ? '厄尔尼诺' : '拉尼娜'
        }方向`
      }
      if (bomPhase !== 'Neutral') {
        s += `，BOM 标准显示 ${bomPhase === 'El Niño' ? '厄尔尼诺' : '拉尼娜'}`
      }
      if (roniArr.length > 0) {
        s += `，RONI=${latestRoni.toFixed(2)}（已去趋势）`
      }
      s += '，需持续监测。'
      return s
    }

    const phaseLabel = noaaPhase === 'El Niño' ? '厄尔尼诺' : '拉尼娜'
    let s = `当前处于${strength ? strength + '强度' : ''}${phaseLabel}状态`
    s += `（ONI=${latestOni.toFixed(2)}℃，连续${oniQuarters}季度）`

    const supports: string[] = []
    if (soiSupport === noaaPhase) supports.push('SOI')
    if (meiSupport === noaaPhase) supports.push('MEI')
    if (supports.length > 0) {
      s += `，${supports.join('、')} 同向确认`
    } else if (soiSupport && soiSupport !== noaaPhase) {
      s += `，SOI 反向需关注`
    }

    if (bomPhase === noaaPhase) {
      s += '，BOM 标准一致'
    } else if (bomPhase !== 'Neutral') {
      s += `，BOM 标准显示${bomPhase === 'El Niño' ? '厄尔尼诺' : '拉尼娜'}，存在分歧`
    }

    if (noaaPhase === 'El Niño') {
      s += '。巴西南部/阿根廷/澳洲东部偏旱，牛肉产量承压。'
    } else {
      s += '。澳洲/阿根廷偏湿，牧草丰产。'
    }
    // RONI 交叉验证提示
    if (roniArr.length > 0) {
      const roniDir =
        latestRoni >= oniThreshold ? '厄尔尼诺' : latestRoni <= -oniThreshold ? '拉尼娜' : '中性'
      s += ` RONI=${latestRoni.toFixed(2)}（${roniDir}，连续${roniQuarters}季）。`
    }
    return s
  }

  return {
    phase: noaaPhase,
    strength,
    oniValue: latestOni,
    oniQuarters,
    roniValue: latestRoni,
    roniQuarters,
    soiValue: latestSoi,
    meiValue: latestMei,
    nino34Anom: latestNino34Anom,
    nino34Bom: latestNino34Bom,
    bomPhase,
    verification,
    summary: buildSummary()
  }
}

// ═══════════════════════════════════════════════════════════════════════════════
// IOD 诊断
// ═══════════════════════════════════════════════════════════════════════════════

export interface IodDiagnosis {
  phase: 'Positive IOD' | 'Negative IOD' | 'Neutral' | 'Off-Season'
  dmiValue: number
  consecutiveMonths: number
  isActiveSeason: boolean
  summary: string
  /** 当 BOM 周度数据延迟 >7 天回退到 CPC 月度数据时的警告信息 */
  dataDelayWarning?: string
}

/**
 * IOD 相位判定
 * - DMI ≥ +0.4℃ 持续 ≥ 2 月 → 正 IOD
 * - DMI ≤ −0.4℃ 持续 ≥ 2 月 → 负 IOD
 * - 仅 5-11 月判定（12-4 月 Off-Season）
 */
export function computeIodDiagnosis(data: ClimateData): IodDiagnosis | null {
  // 优先用 BOM 周度 IOD（高频、更及时），月度 DMI 作为 fallback
  const weeklyArr = data.iodWeekly ?? []
  const monthlyArr = data.iod ?? []

  // 判断用哪个数据源：周度有数据且最新在 7 天内则用周度
  const now = new Date()
  const sevenDaysAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10)
  const useWeekly = weeklyArr.length > 0 && weeklyArr[weeklyArr.length - 1].date >= sevenDaysAgo

  const arr = useWeekly ? weeklyArr : monthlyArr
  const sourceLabel = useWeekly ? 'BOM 周度' : 'CPC 月度'

  // 当周度数据存在但最新条目超过 7 天时，标记数据延迟警告
  const dataDelayNote =
    !useWeekly && weeklyArr.length > 0 ? '（BOM周度数据延迟>7天，已回退至CPC月度数据）' : ''
  const dataDelayWarning: string | undefined =
    dataDelayNote || undefined
  if (arr.length === 0) return null

  const sorted = [...arr].sort((a, b) => b.date.localeCompare(a.date))
  const latest = sorted[0]
  const latestMonth = parseInt(latest.date.split('-')[1], 10)
  const isActiveSeason = latestMonth >= 5 && latestMonth <= 11

  if (!isActiveSeason) {
    return {
      phase: 'Off-Season',
      dmiValue: latest.value,
      consecutiveMonths: 0,
      isActiveSeason: false,
      dataDelayWarning,
      summary: `当前 ${latestMonth} 月不在 IOD 活动季（5-11 月），${sourceLabel} IOD=${latest.value.toFixed(2)}，暂不判定。${dataDelayNote}`
    }
  }

  const dmiThreshold = 0.4
  let consecutiveMonths = 0
  let phase: IodDiagnosis['phase'] = 'Neutral'

  // sorted is descending (latest first), iterate from index 0 to count consecutive recent months
  if (latest.value >= dmiThreshold) {
    for (let i = 0; i < sorted.length; i++) {
      if (sorted[i].value >= dmiThreshold) {
        consecutiveMonths++
      } else {
        break
      }
    }
    if (consecutiveMonths >= 2) phase = 'Positive IOD'
  } else if (latest.value <= -dmiThreshold) {
    for (let i = 0; i < sorted.length; i++) {
      if (sorted[i].value <= -dmiThreshold) {
        consecutiveMonths++
      } else {
        break
      }
    }
    if (consecutiveMonths >= 2) phase = 'Negative IOD'
  }

  const phaseLabel =
    phase === 'Positive IOD' ? '正 IOD' : phase === 'Negative IOD' ? '负 IOD' : '中性'
  const impact =
    phase === 'Positive IOD'
      ? '澳洲南部/东部降水偏少、偏旱，牧草生长受抑制。'
      : phase === 'Negative IOD'
        ? '澳洲降水偏多，牧草丰产有利。'
        : '无明确 IOD 信号，印度洋偶极子处于中性。'

  return {
    phase,
    dmiValue: latest.value,
    consecutiveMonths,
    isActiveSeason: true,
    dataDelayWarning,
    summary: `IOD 相位：${phaseLabel}（${sourceLabel} IOD=${latest.value.toFixed(2)}，连续${consecutiveMonths}月）。${impact}${dataDelayNote}`
  }
}

// ═══════════════════════════════════════════════════════════════════════════════
// PDO/AMO 诊断
// ═══════════════════════════════════════════════════════════════════════════════

export interface PdoAmoDiagnosis {
  pdoPhase: 'Positive' | 'Negative'
  pdoValue: number
  amoPhase: 'Warm' | 'Cold'
  amoValue: number
  combinedSignal: string
}

/**
 * PDO/AMO 背景标签
 */
export function computePdoAmoDiagnosis(data: ClimateData): PdoAmoDiagnosis | null {
  const pdoArr = data.pdo ?? []
  const amoArr = data.amo ?? []

  if (pdoArr.length === 0 && amoArr.length === 0) return null

  const pdoValue = pdoArr.length > 0 ? pdoArr[pdoArr.length - 1].value : 0
  const amoValue = amoArr.length > 0 ? amoArr[amoArr.length - 1].value : 0

  const pdoPhase: 'Positive' | 'Negative' = pdoValue >= 0 ? 'Positive' : 'Negative'
  const amoPhase: 'Warm' | 'Cold' = amoValue >= 0 ? 'Warm' : 'Cold'

  let combinedSignal: string
  if (pdoPhase === 'Negative' && amoPhase === 'Warm') {
    combinedSignal =
      '负 PDO 叠加 AMO 暖位相：北太平洋冷异常增强东亚冬季风，南美/澳洲牧区降水偏少风险升高。'
  } else if (pdoPhase === 'Negative' && amoPhase === 'Cold') {
    combinedSignal = '负 PDO + AMO 冷位相：全球变暖信号偏弱，中纬度牧区偏冷偏干。'
  } else if (pdoPhase === 'Positive' && amoPhase === 'Warm') {
    combinedSignal = '正 PDO + AMO 暖位相：全球偏暖信号增强，北美西部/巴西南部偏旱。'
  } else {
    combinedSignal = '正 PDO + AMO 冷位相：北太平洋暖异常，北美西海岸偏暖湿。'
  }

  return { pdoPhase, pdoValue, amoPhase, amoValue, combinedSignal }
}

// ═══════════════════════════════════════════════════════════════════════════════
// MJO 诊断
// ═══════════════════════════════════════════════════════════════════════════════

export interface MjoDiagnosis {
  currentPhase: number
  amplitude: number
  rmm1: number
  rmm2: number
  phaseLabel: string
  isActive: boolean
  propagationDirection: 'eastward' | 'westward' | 'stationary'
  pastoralImpact: string
  summary: string
}

const MJO_PHASE_LABELS: Record<number, string> = {
  1: '西非/大西洋',
  2: '印度洋西部',
  3: '印度洋东部',
  4: '海洋大陆(印尼)',
  5: '海洋大陆(澳洲北)',
  6: '西太平洋',
  7: '太平洋中部',
  8: '东太平洋/南美'
}

const MJO_PASTORAL_IMPACT: Record<number, string> = {
  4: '澳洲北部降水偏多，印尼牧草生长有利',
  5: '澳洲北部降水偏多，牧区利好',
  6: '西太平洋降水偏多',
  7: '中太平洋降水偏少',
  8: '南美降水偏多，阿根廷/巴西牧区利好',
  1: '南美降水偏多，阿根廷/巴西牧区利好',
  2: '印度洋西部降水偏多',
  3: '印度洋东部降水偏多'
}

export function computeMjoDiagnosis(data: ClimateData): MjoDiagnosis | null {
  const points = data.mjoRmm ?? []
  if (points.length === 0) return null

  const sorted = [...points].sort((a, b) => b.date.localeCompare(a.date))
  const latest = sorted[0]
  const phase = latest.phase || 0
  const amplitude = latest.amplitude || 0
  const isActive = amplitude >= 1.0

  const recent5 = sorted.slice(0, 5)
  const prev5 = sorted.slice(5, 10)
  let propagationDirection: 'eastward' | 'westward' | 'stationary' = 'stationary'
  if (recent5.length >= 3 && prev5.length >= 3) {
    const avgRecent = recent5.reduce((s, p) => s + (p.phase || 0), 0) / recent5.length
    const avgPrev = prev5.reduce((s, p) => s + (p.phase || 0), 0) / prev5.length
    const diff = avgRecent - avgPrev
    if (diff > 0.3 && diff < 4) propagationDirection = 'eastward'
    else if (diff < -0.3 && diff > -4) propagationDirection = 'westward'
  }

  const phaseLabel = MJO_PHASE_LABELS[phase] || '弱MJO'
  const pastoralImpact =
    isActive && phase > 0
      ? MJO_PASTORAL_IMPACT[phase] || '暂无明确牧区影响'
      : 'MJO 不活跃，无明确牧区影响信号'

  const dirLabel =
    propagationDirection === 'eastward'
      ? '东传'
      : propagationDirection === 'westward'
        ? '西传'
        : '停滞'
  const summary = isActive
    ? `MJO 活跃于相位${phase}（${phaseLabel}），振幅 ${amplitude.toFixed(2)}，${dirLabel}。${pastoralImpact}。`
    : `MJO 当前不活跃（振幅 ${amplitude.toFixed(2)}<1），热带季节内信号偏弱。`

  return {
    currentPhase: phase,
    amplitude,
    rmm1: latest.rmm1,
    rmm2: latest.rmm2,
    phaseLabel,
    isActive,
    propagationDirection,
    pastoralImpact,
    summary
  }
}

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

// ═══════════════════════════════════════════════════════════════════════════════
// v2.0 气候 Tab 重组：叠加态诊断 + 综合判断 + 遥相关诊断
// ═══════════════════════════════════════════════════════════════════════════════

/**
 * ENSO × IOD 叠加态效应映射表（9 种组合，纯气候描述）
 *
 * 每个组合包含 5 个区域的气候效应：
 *   - tropical_pacific:     热带中东太平洋
 *   - indian_ocean:          印度洋
 *   - maritime_continent:    海洋大陆（印尼-澳洲北部）
 *   - east_asia:             东亚
 *   - north_america:         北美
 */
export const SUPERPOSITION_MAP: Record<SuperpositionKey, Record<string, ClimateEffect>> = {
  'El Niño_Positive': {
    tropical_pacific: {
      level: 'strong_enhance',
      description: '热带中东太平洋异常偏暖，Walker环流显著减弱'
    },
    indian_ocean: { level: 'enhance', description: '印度洋对流增强，印尼-澳洲区域下沉异常' },
    maritime_continent: { level: 'strong_suppress', description: '海洋大陆降水显著偏少' },
    east_asia: { level: 'suppress', description: '东亚冬季风偏弱，气温偏高' },
    north_america: { level: 'enhance', description: '北美南部降水偏多，太平洋风暴路径偏南' }
  },
  'El Niño_Neutral': {
    tropical_pacific: { level: 'enhance', description: '热带中东太平洋偏暖，IOD中性不叠加' },
    indian_ocean: { level: 'neutral', description: '印度洋无明显偶极子信号' },
    maritime_continent: { level: 'suppress', description: '海洋大陆降水偏少' },
    east_asia: { level: 'neutral', description: '东亚无明显异常信号' },
    north_america: { level: 'enhance', description: '北美南部降水偏多' }
  },
  'El Niño_Negative': {
    tropical_pacific: {
      level: 'enhance',
      description: '热带中东太平洋偏暖，但负IOD部分抵消Walker环流异常'
    },
    indian_ocean: { level: 'suppress', description: '印度洋对流减弱，部分抵消El Niño效应' },
    maritime_continent: {
      level: 'neutral',
      description: 'El Niño与负IOD效应部分抵消，降水接近正常'
    },
    east_asia: { level: 'neutral', description: '东亚信号不明确' },
    north_america: { level: 'enhance', description: '北美南部降水偏多' }
  },
  'La Niña_Positive': {
    tropical_pacific: {
      level: 'suppress',
      description: '热带中东太平洋偏冷，但正IOD部分抵消Walker环流增强'
    },
    indian_ocean: { level: 'enhance', description: '印度洋对流增强，部分抵消La Niña效应' },
    maritime_continent: {
      level: 'neutral',
      description: 'La Niña与正IOD效应部分抵消，降水接近正常'
    },
    east_asia: { level: 'neutral', description: '东亚信号不明确' },
    north_america: { level: 'suppress', description: '北美南部降水偏少' }
  },
  'La Niña_Neutral': {
    tropical_pacific: { level: 'suppress', description: '热带中东太平洋偏冷，Walker环流增强' },
    indian_ocean: { level: 'neutral', description: '印度洋无明显偶极子信号' },
    maritime_continent: { level: 'enhance', description: '海洋大陆降水偏多' },
    east_asia: { level: 'suppress', description: '东亚冬季风偏强，气温偏低' },
    north_america: { level: 'suppress', description: '北美南部降水偏少' }
  },
  'La Niña_Negative': {
    tropical_pacific: {
      level: 'strong_suppress',
      description: '热带中东太平洋显著偏冷，负IOD叠加增强Walker环流'
    },
    indian_ocean: { level: 'suppress', description: '印度洋对流减弱，增强La Niña效应' },
    maritime_continent: {
      level: 'strong_enhance',
      description: '海洋大陆降水显著偏多，洪水风险升高'
    },
    east_asia: { level: 'strong_suppress', description: '东亚冬季风显著偏强，冷冬风险升高' },
    north_america: { level: 'suppress', description: '北美南部降水偏少，干旱风险升高' }
  },
  Neutral_Positive: {
    tropical_pacific: { level: 'neutral', description: 'ENSO中性，正IOD主导印度洋异常' },
    indian_ocean: { level: 'enhance', description: '印度洋对流增强' },
    maritime_continent: { level: 'suppress', description: '海洋大陆降水偏少' },
    east_asia: { level: 'neutral', description: '东亚无明显异常信号' },
    north_america: { level: 'neutral', description: '北美无明显异常信号' }
  },
  Neutral_Neutral: {
    tropical_pacific: { level: 'neutral', description: '热带太平洋和印度洋均无明显异常信号' },
    indian_ocean: { level: 'neutral', description: '印度洋状态正常' },
    maritime_continent: { level: 'neutral', description: '海洋大陆降水正常' },
    east_asia: { level: 'neutral', description: '东亚状态正常' },
    north_america: { level: 'neutral', description: '北美状态正常' }
  },
  Neutral_Negative: {
    tropical_pacific: { level: 'neutral', description: 'ENSO中性，负IOD主导印度洋异常' },
    indian_ocean: { level: 'suppress', description: '印度洋对流减弱' },
    maritime_continent: { level: 'enhance', description: '海洋大陆降水偏多' },
    east_asia: { level: 'neutral', description: '东亚无明显异常信号' },
    north_america: { level: 'neutral', description: '北美无明显异常信号' }
  }
}

/**
 * ENSO × IOD 叠加态诊断
 *
 * 将 computeEnsoDiagnosis 和 computeIodDiagnosis 的结果组合，
 * 查 SUPERPOSITION_MAP 获取 5 个区域的气候叠加效应。
 * IOD Off-Season 时 fallback 为 Neutral。
 *
 * @param ensoDiag - ENSO 诊断结果（来自 computeEnsoDiagnosis）
 * @param iodDiag  - IOD 诊断结果（来自 computeIodDiagnosis）
 * @returns SuperpositionDiagnosis 叠加态诊断结果
 */
export function computeSuperpositionDiagnosis(
  ensoDiag: EnsoDiagnosis | null,
  iodDiag: IodDiagnosis | null
): SuperpositionDiagnosis | null {
  if (!ensoDiag) return null

  // ENSO 相位映射：'El Niño' | 'La Niña' | 'Neutral'
  const ensoPhase = ensoDiag.phase

  // IOD 相位映射：Off-Season → fallback 为 Neutral
  let iodPhase: 'Positive' | 'Neutral' | 'Negative' = 'Neutral'
  if (iodDiag) {
    if (iodDiag.phase === 'Positive IOD') {
      iodPhase = 'Positive'
    } else if (iodDiag.phase === 'Negative IOD') {
      iodPhase = 'Negative'
    } else if (iodDiag.phase === 'Off-Season') {
      // IOD Off-Season 时 fallback 为 Neutral
      iodPhase = 'Neutral'
    }
    // 'Neutral' 保持默认
  }

  const key: SuperpositionKey = `${ensoPhase}_${iodPhase}`
  const climateEffects = SUPERPOSITION_MAP[key] ?? SUPERPOSITION_MAP['Neutral_Neutral']

  // 构建中文摘要
  const ensoLabel =
    ensoPhase === 'El Niño' ? '厄尔尼诺' : ensoPhase === 'La Niña' ? '拉尼娜' : 'ENSO中性'
  const iodLabel = iodDiag
    ? iodDiag.phase === 'Positive IOD'
      ? '正IOD'
      : iodDiag.phase === 'Negative IOD'
        ? '负IOD'
        : iodDiag.phase === 'Off-Season'
          ? 'IOD非活动季（按中性处理）'
          : 'IOD中性'
    : 'IOD数据缺失'

  const summary =
    `当前叠加态：${ensoLabel} × ${iodLabel}。` +
    Object.entries(climateEffects)
      .map(([region, effect]) => {
        const regionLabels: Record<string, string> = {
          tropical_pacific: '热带太平洋',
          indian_ocean: '印度洋',
          maritime_continent: '海洋大陆',
          east_asia: '东亚',
          north_america: '北美'
        }
        return `${regionLabels[region] ?? region}：${effect.description}`
      })
      .join('；')

  return {
    key,
    ensoPhase,
    iodPhase,
    oniValue: ensoDiag.oniValue,
    dmiValue: iodDiag?.dmiValue ?? 0,
    climateEffects,
    summary
  }
}

/**
 * 综合气候判断（ENSO + IOD + PDO 三信号交叉验证）
 *
 * 置信度规则：
 *   - 3/3 信号方向一致 → high
 *   - 2/3 信号方向一致 → medium
 *   - 其他（≤1/3 或无信号） → low
 *
 * @param ensoDiag - ENSO 诊断结果
 * @param iodDiag  - IOD 诊断结果
 * @param pdoDiag  - PDO/AMO 诊断结果
 * @returns ClimateJudgment 综合气候判断
 */
export function computeClimateJudgment(
  ensoDiag: EnsoDiagnosis | null,
  iodDiag: IodDiagnosis | null,
  pdoDiag: PdoAmoDiagnosis | null
): ClimateJudgment {
  const keyDrivers: string[] = []
  const signals: Array<{ name: string; direction: 'warm' | 'cold' | 'neutral' }> = []

  // 收集各信号方向
  if (ensoDiag) {
    const dir =
      ensoDiag.phase === 'El Niño' ? 'warm' : ensoDiag.phase === 'La Niña' ? 'cold' : 'neutral'
    signals.push({ name: 'ENSO', direction: dir })
    if (ensoDiag.phase !== 'Neutral') {
      keyDrivers.push(
        `${ensoDiag.phase === 'El Niño' ? '厄尔尼诺' : '拉尼娜'}（ONI=${ensoDiag.oniValue.toFixed(2)}）`
      )
    }
  }

  if (iodDiag) {
    const dir =
      iodDiag.phase === 'Positive IOD'
        ? 'warm'
        : iodDiag.phase === 'Negative IOD'
          ? 'cold'
          : 'neutral'
    signals.push({ name: 'IOD', direction: dir })
    if (iodDiag.phase === 'Positive IOD' || iodDiag.phase === 'Negative IOD') {
      keyDrivers.push(
        `${iodDiag.phase === 'Positive IOD' ? '正IOD' : '负IOD'}（DMI=${iodDiag.dmiValue.toFixed(2)}）`
      )
    }
  }

  if (pdoDiag) {
    const dir = pdoDiag.pdoPhase === 'Positive' ? 'warm' : 'cold'
    signals.push({ name: 'PDO', direction: dir })
    keyDrivers.push(
      `PDO ${pdoDiag.pdoPhase === 'Positive' ? '正' : '负'}相位（${pdoDiag.pdoValue.toFixed(2)}）`
    )
  }

  // 计算信号一致性
  const activeSignals = signals.filter((s) => s.direction !== 'neutral')
  let consistentCount = 0
  if (activeSignals.length >= 2) {
    // 统计多数方向
    const warmCount = activeSignals.filter((s) => s.direction === 'warm').length
    const coldCount = activeSignals.filter((s) => s.direction === 'cold').length
    consistentCount = Math.max(warmCount, coldCount)
  } else if (activeSignals.length === 1) {
    consistentCount = 1
  }

  let confidence: 'high' | 'medium' | 'low'
  if (consistentCount >= 3) {
    confidence = 'high'
  } else if (consistentCount >= 2) {
    confidence = 'medium'
  } else {
    confidence = 'low'
  }

  // 生成主文本
  let mainText: string
  if (keyDrivers.length === 0) {
    mainText = '当前各气候信号均处于中性状态，无明显异常驱动因素。全球牧区气候风险处于背景水平。'
  } else {
    const driverList = keyDrivers.join('、')
    const confLabel =
      confidence === 'high' ? '高度一致' : confidence === 'medium' ? '部分一致' : '信号分散'
    mainText = `主要气候驱动因子：${driverList}。多信号${confLabel}，置信度${confidence === 'high' ? '高' : confidence === 'medium' ? '中等' : '偏低'}。`
  }

  return { mainText, confidence, keyDrivers }
}

/**
 * 遥相关综合诊断
 *
 * 读取 AO/AAO、NAO、EA/WR、遥相关（PNA）最新值，
 * 判定各信号相位（>0 = Positive，<0 = Negative），
 * 多数投票生成综合 summary。
 *
 * @param data - 气候数据（需包含 aoAao / nao / eaWr / teleconn）
 * @returns TeleconnectionDiagnosis 遥相关诊断结果
 */
export function computeTeleconnectionDiagnosis(data: ClimateData): TeleconnectionDiagnosis | null {
  const aoAaoArr = data.aoAao ?? []
  const naoArr = data.nao ?? []
  const eaWrArr = data.eaWr ?? []
  const teleconnArr = data.teleconn ?? []

  // 如果没有遥相关数据，返回 null
  if (
    aoAaoArr.length === 0 &&
    naoArr.length === 0 &&
    eaWrArr.length === 0 &&
    teleconnArr.length === 0
  ) {
    return null
  }

  // 取各信号最新值
  const latestAo = aoAaoArr.length > 0 ? aoAaoArr[aoAaoArr.length - 1].ao : 0
  const latestNao = naoArr.length > 0 ? naoArr[naoArr.length - 1].value : 0
  const latestEaWr = eaWrArr.length > 0 ? eaWrArr[eaWrArr.length - 1].value : 0
  const latestPna = teleconnArr.length > 0 ? teleconnArr[teleconnArr.length - 1].pna : 0

  const signals: TeleconnectionDiagnosis['signals'] = [
    {
      name: 'AO',
      phase: latestAo > 0 ? 'Positive' : latestAo < 0 ? 'Negative' : 'Neutral',
      value: latestAo,
      threshold: 0,
      climateEffect:
        latestAo > 0
          ? '极地冷空气被锁住，中纬度偏暖，美国/欧洲牧区冬季偏暖'
          : latestAo < 0
            ? '冷空气南下风险，美国/欧洲/阿根廷可能出现寒潮，影响越冬牧草'
            : '无明显AO信号'
    },
    {
      name: 'NAO',
      phase: latestNao > 0 ? 'Positive' : latestNao < 0 ? 'Negative' : 'Neutral',
      value: latestNao,
      threshold: 0,
      climateEffect:
        latestNao > 0
          ? '美国东部/北欧暖湿，欧洲牧草生长季延长'
          : latestNao < 0
            ? '美国东部冷冬、欧洲干冷，饲料成本上升'
            : '无明显NAO信号'
    },
    {
      name: 'EAWR',
      phase: latestEaWr > 0 ? 'Positive' : latestEaWr < 0 ? 'Negative' : 'Neutral',
      value: latestEaWr,
      threshold: 0,
      climateEffect:
        latestEaWr > 0
          ? '西欧偏湿、俄罗斯偏旱，影响欧洲饲料谷物产区'
          : latestEaWr < 0
            ? '西欧偏旱、俄罗斯偏湿，黑海谷物产区利好'
            : '无明显EA/WR信号'
    },
    {
      name: 'PNA',
      phase: latestPna > 0 ? 'Positive' : latestPna < 0 ? 'Negative' : 'Neutral',
      value: latestPna,
      threshold: 0,
      climateEffect:
        latestPna > 0
          ? '北美西部高压脊，美国东南部偏冷，影响美国东南牧区'
          : latestPna < 0
            ? '北美西部低压槽，美国西北部偏湿冷'
            : '无明显PNA信号'
    }
  ]

  // 多数投票生成 summary
  const activePhases = signals.filter((s) => s.phase !== 'Neutral')
  const positiveCount = activePhases.filter((s) => s.phase === 'Positive').length
  const negativeCount = activePhases.filter((s) => s.phase === 'Negative').length

  let summary: string
  if (activePhases.length === 0) {
    summary =
      '当前四大遥相关信号（AO/NAO/EAWR/PNA）均处于中性状态，无明显中高纬度大气环流异常。全球牧区气候风险处于背景水平。'
  } else {
    const dominant =
      positiveCount > negativeCount
        ? '正相位主导'
        : negativeCount > positiveCount
          ? '负相位主导'
          : '正负相位均衡'
    const activeList = activePhases
      .map((s) => `${s.name}(${s.phase === 'Positive' ? '+' : '-'})`)
      .join('、')
    summary = `当前遥相关信号：${activeList} 活跃，${dominant}。`

    if (positiveCount >= 3) {
      summary += '多个正相位信号叠加，中纬度偏暖，美国/欧洲牧区冬季气温偏高，饲料成本压力减轻。'
    } else if (negativeCount >= 3) {
      summary += '多个负相位信号叠加，冷空气南下风险升高，需关注美国东部和欧洲牧区的寒潮风险。'
    } else {
      summary += '信号方向不一致，区域气候模式复杂，建议逐区域评估风险。'
    }
  }

  return { signals, summary }
}
