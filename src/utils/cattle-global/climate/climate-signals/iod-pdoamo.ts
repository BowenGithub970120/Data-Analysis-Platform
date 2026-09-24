/**
 * IOD（印度洋偶极子）与 PDO / AMO 年代际振荡诊断
 *
 * 从 climate/climate-signals.ts（1063 行单体）按气候指数主题拆分而来。
 * 原文件退化为 barrel，对外 API 完全不变。
 */

import type { ClimateData } from '@/types/cattle-global'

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
  const dataDelayWarning: string | undefined = dataDelayNote || undefined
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
