/**
 * MJO（ Madden-Julian 振荡）相位诊断与牧业影响映射
 *
 * 从 climate/climate-signals.ts（1063 行单体）按气候指数主题拆分而来。
 * 原文件退化为 barrel，对外 API 完全不变。
 */

import type { ClimateData } from '@/types/cattle-global'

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
