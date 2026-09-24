/**
 * 多气候指数叠加态诊断（ENSO × IOD 等组合态影响表）
 *
 * 从 climate/climate-signals.ts（1063 行单体）按气候指数主题拆分而来。
 * 原文件退化为 barrel，对外 API 完全不变。
 */

import type {
  ClimateEffect,
  EnsoDiagnosis,
  SuperpositionDiagnosis,
  SuperpositionKey
} from '@/types/cattle-global'
import type { IodDiagnosis } from './iod-pdoamo'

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
