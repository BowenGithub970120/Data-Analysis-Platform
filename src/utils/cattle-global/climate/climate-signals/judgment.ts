/**
 * 气候综合判断与遥相关诊断（teleconnection）
 *
 * 从 climate/climate-signals.ts（1063 行单体）按气候指数主题拆分而来。
 * 原文件退化为 barrel，对外 API 完全不变。
 */

import type {
  ClimateData,
  ClimateJudgment,
  EnsoDiagnosis,
  TeleconnectionDiagnosis
} from '@/types/cattle-global'
import type { IodDiagnosis, PdoAmoDiagnosis } from './iod-pdoamo'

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
