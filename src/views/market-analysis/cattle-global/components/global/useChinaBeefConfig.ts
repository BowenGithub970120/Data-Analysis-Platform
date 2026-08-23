/**
 * useChinaBeefConfig
 * ==================
 * Composable: 中国牛肉供需平衡表配置参数管理。
 *
 * 从 ChinaBeefSection 中提取配置面板相关的状态与逻辑：
 *   - 配置参数从后端拉取（fetchConfig）
 *   - 本地编辑副本管理（local + original 快照）
 *   - 单个值更新（updateRate / updateCarcassWeight）
 *   - 应用配置到后端 + 重置
 *   - 是否有未保存变更（hasConfigChanges）
 */

import { ref, computed } from 'vue'
import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import { useCattleGlobalStore } from '@/store/modules/cattle-global'
import type { OuterTabName } from '@/types/cattle-global'

/** 中国牛肉平衡表配置 API */
const configApi = createRawApi(API_PREFIX.CATTLE_GLOBAL)

/** 比率中文标签（与表格指标名称一致） */
export const RATE_LABELS: Record<string, string> = {
  NORMAL_CULL_RATE: '直接淘汰量',
  CALF_RATE: '理论新生犊牛（奶用母牛）',
  HEIFER_RATE: '小母牛（补充奶用母牛存栏）',
  BULL_RATE: '小公牛（转为育肥公牛存栏）',
  DAIRY_CULL_RATE: '理论奶用母牛淘汰',
  BEEF_CULL_RATE: '理论肉用母牛淘汰',
  FATTENING_OUT_RATE: '理论育肥公牛出栏'
}

/** 预测增长率中文标签（与后端 FORECAST_GROWTH_RATES key 一一对应） */
export const GROWTH_LABELS: Record<string, string> = {
  beg_stocks: '期初存栏',
  dairy_cow_beg: '期初奶用母牛存栏',
  beef_cow_beg: '期初肉用母牛存栏',
  calf_crop: '实际新生犊牛量',
  total_slaughter: '总屠宰量千头',
  carcass_weight: '胴体重',
  loss: '损失量'
}

/** 预测增长率涉及的预测年份 */
export const FORECAST_YEARS = ['2027', '2028', '2029'] as const

/** 配置面板每行的小字公式提示（展示该比率如何作用于计算） */
export const RATE_FORMULAS: Record<string, string> = {
  NORMAL_CULL_RATE: '理论新生犊牛（奶用母牛） × 10%',
  CALF_RATE: '期初奶用母牛存栏 × 55%',
  HEIFER_RATE: '（新生犊牛 - 直接淘汰量）× 50%',
  BULL_RATE: '（新生犊牛 - 直接淘汰量）× 50%',
  DAIRY_CULL_RATE: '期初奶用母牛存栏 × 20%',
  BEEF_CULL_RATE: '期初肉用母牛存栏 × 25%',
  FATTENING_OUT_RATE: '期初育肥公牛存栏 × 65%'
}

export function useChinaBeefConfig() {
  // ── 状态 ──

  const localTheoreticalCullRates = ref<Record<string, Record<string, number>>>({})
  const originalTheoreticalCullRates = ref<Record<string, Record<string, number>>>({})

  const localCarcassWeights = ref<Record<string, number>>({})
  const originalCarcassWeights = ref<Record<string, number>>({})

  const localForecastGrowthRates = ref<Record<string, Record<string, number>>>({})
  const originalForecastGrowthRates = ref<Record<string, Record<string, number>>>({})

  // ── 方法 ──

  /** 深拷贝辅助：对 undefined/null 返回空对象，避免 JSON.parse(undefined) 报错 */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const safeClone = (v: unknown): Record<string, any> => {
    if (v == null) return {}
    if (typeof v !== 'object') return {}
    try {
      return JSON.parse(JSON.stringify(v))
    } catch {
      return {}
    }
  }

  /** 从后端拉取配置参数 */
  async function fetchConfig(): Promise<void> {
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
      const raw = await configApi.get<any>('/china/config')
      // 安全赋值：API 可能返回 undefined 或缺少字段
      // 注意：createRawApi 的 parseRawResponse 直接返回 res.json()，
      // 不会自动提取 data 字段，所以 raw 可能是 { success, data: {...} } 或直接是 data
      const data = raw?.data ?? raw
      localTheoreticalCullRates.value = safeClone(data?.theoreticalCullRates) as Record<
        string,
        Record<string, number>
      >
      originalTheoreticalCullRates.value = safeClone(data?.theoreticalCullRates) as Record<
        string,
        Record<string, number>
      >
      localCarcassWeights.value = safeClone(data?.carcassWeights) as Record<string, number>
      originalCarcassWeights.value = safeClone(data?.carcassWeights) as Record<string, number>
      localForecastGrowthRates.value = safeClone(data?.forecastGrowthRates) as Record<
        string,
        Record<string, number>
      >
      originalForecastGrowthRates.value = safeClone(data?.forecastGrowthRates) as Record<
        string,
        Record<string, number>
      >
    } catch (err) {
      console.error('[ChinaBeefSection] fetchConfig failed:', err)
      // 静默降级：所有配置保持空对象，不影响页面渲染
    }
  }

  /** 更新单个比率值（输入为百分比显示值 0-100，内部存储为 0-1 小数） */
  function updateRate(rateName: string, year: string, displayValue: number): void {
    if (isNaN(displayValue) || displayValue < 0 || displayValue > 100) return
    if (!localTheoreticalCullRates.value[rateName]) return
    localTheoreticalCullRates.value[rateName][year] = displayValue / 100
  }

  /** 更新单个年份胴体重值 */
  function updateCarcassWeight(year: string, value: number): void {
    if (isNaN(value) || value < 0) return
    localCarcassWeights.value[year] = value
  }

  /** 应用配置：提交到后端并触发数据刷新 */
  async function applyConfig(): Promise<void> {
    try {
      await configApi.put('/china/config', {
        theoreticalCullRates: localTheoreticalCullRates.value,
        carcassWeights: localCarcassWeights.value,
        forecastGrowthRates: localForecastGrowthRates.value
      })
      // 更新原始快照为当前值
      originalTheoreticalCullRates.value = JSON.parse(
        JSON.stringify(localTheoreticalCullRates.value)
      )
      originalCarcassWeights.value = JSON.parse(JSON.stringify(localCarcassWeights.value))
      originalForecastGrowthRates.value = JSON.parse(JSON.stringify(localForecastGrowthRates.value))
      // 强制重新加载 global tab 数据以反映新配置
      const store = useCattleGlobalStore()
      await store.loadTabData('global-supply-demand' as OuterTabName, { force: true })
    } catch (err) {
      console.error('[ChinaBeefSection] applyConfig failed:', err)
    }
  }

  /** 重置：恢复到上次从后端拉取的值 */
  function resetConfig(): void {
    localTheoreticalCullRates.value = JSON.parse(JSON.stringify(originalTheoreticalCullRates.value))
    localCarcassWeights.value = JSON.parse(JSON.stringify(originalCarcassWeights.value))
    localForecastGrowthRates.value = JSON.parse(JSON.stringify(originalForecastGrowthRates.value))
  }

  // ── 派生 ──

  /** 是否有未保存的配置变更 */
  const hasConfigChanges = computed(() => {
    const ratesChanged =
      JSON.stringify(localTheoreticalCullRates.value) !==
      JSON.stringify(originalTheoreticalCullRates.value)
    const weightsChanged =
      JSON.stringify(localCarcassWeights.value) !== JSON.stringify(originalCarcassWeights.value)
    const growthChanged =
      JSON.stringify(localForecastGrowthRates.value) !==
      JSON.stringify(originalForecastGrowthRates.value)
    return ratesChanged || weightsChanged || growthChanged
  })

  return {
    // 状态
    localTheoreticalCullRates,
    originalTheoreticalCullRates,
    localCarcassWeights,
    originalCarcassWeights,
    localForecastGrowthRates,
    originalForecastGrowthRates,
    // 方法
    fetchConfig,
    updateRate,
    updateCarcassWeight,
    applyConfig,
    resetConfig,
    // 派生
    hasConfigChanges
  }
}
