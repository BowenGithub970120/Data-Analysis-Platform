/**
 * ENSO（厄尔尼诺/南方涛动）诊断：ONI 海温距平 → 相位判定与强度分级
 *
 * 从 climate/climate-signals.ts（1063 行单体）按气候指数主题拆分而来。
 * 原文件退化为 barrel，对外 API 完全不变。
 */

import type { ClimateData, EnsoDiagnosis } from '@/types/cattle-global'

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
