/**
 * useCountryDiagnostics.ts
 * 分国诊断状态管理
 *
 * 管理国别选择器、CountryDiagnosticView 的数据派生逻辑。
 * 每个国家拥有独立的 ModelDiagnosticsData，通过 countryDiagnosticsMap 访问。
 */
import { ref, computed } from 'vue'
import type { ModelDiagnosticsData } from '@/api/market/market-insight'
import { COUNTRY_KEYS, COUNTRY_SUMMARY_LABELS } from './useInsightState'
import { useMarketInsightStore } from '@/store/modules/market-insight'

export function useCountryDiagnostics() {
  const store = useMarketInsightStore()

  // ── 当前选中国别（'summary' = 汇总视图） ────────────────────────────
  const selectedCountry = ref<string>('summary')

  // ── 所有可用国别（含汇总） ──────────────────────────────────────────
  const availableCountries = computed(() => {
    const countries = COUNTRY_KEYS.filter((key) => store.countryDiagnosticsMap?.[key] !== undefined)
    return ['summary', ...countries]
  })

  // ── 当前国别标签 ──────────────────────────────────────────────────
  const selectedCountryLabel = computed(() => {
    if (selectedCountry.value === 'summary') return '汇总（全部国家）'
    return COUNTRY_SUMMARY_LABELS[selectedCountry.value] || selectedCountry.value
  })

  // ── 当前国别诊断数据 ──────────────────────────────────────────────
  const currentDiagnostics = computed<ModelDiagnosticsData | null>(() => {
    if (selectedCountry.value === 'summary') return null
    return store.countryDiagnosticsMap?.[selectedCountry.value] ?? null
  })

  // ── 当前国别的模型名称 ────────────────────────────────────────────
  const currentModelName = computed(() => {
    const detail = store.countryModelDetailMap?.[selectedCountry.value]
    return detail?.model_name ?? selectedCountry.value
  })

  // ── 是否有任何诊断数据 ────────────────────────────────────────────
  const hasAnyDiagnostics = computed(() => {
    return Object.keys(store.countryDiagnosticsMap ?? {}).length > 0
  })

  // ── 汇总视图：各国家 MAPE 列表 ─────────────────────────────────────
  const countryMapeList = computed(() => {
    return COUNTRY_KEYS.filter((key) => store.countryModelDetailMap?.[key])
      .map((key) => ({
        key,
        label: COUNTRY_SUMMARY_LABELS[key] || key,
        mape: store.countryModelDetailMap?.[key]?.backtest_mape ?? null,
        modelName: store.countryModelDetailMap?.[key]?.model_name ?? '-',
        forecastValue: store.countryModelDetailMap?.[key]?.forecast_value ?? null,
        status: store.countryModelDetailMap?.[key]?.status ?? 'unknown'
      }))
      .sort((a, b) => {
        // 按 MAPE 升序（null 排最后）
        if (a.mape === null && b.mape === null) return 0
        if (a.mape === null) return 1
        if (b.mape === null) return -1
        return a.mape - b.mape
      })
  })

  // ── 汇总视图：加权平均 MAPE ────────────────────────────────────────
  const weightedMape = computed(() => {
    const valid = countryMapeList.value.filter((c) => c.mape !== null && c.forecastValue !== null)
    if (valid.length === 0) return null
    const totalWeight = valid.reduce((sum, c) => sum + (c.forecastValue ?? 0), 0)
    if (totalWeight === 0) return null
    const weighted = valid.reduce((sum, c) => sum + (c.mape ?? 0) * (c.forecastValue ?? 0), 0)
    return weighted / totalWeight
  })

  // ── 选择国别 ──────────────────────────────────────────────────────
  function selectCountry(country: string) {
    selectedCountry.value = country
  }

  return {
    selectedCountry,
    selectedCountryLabel,
    availableCountries,
    currentDiagnostics,
    currentModelName,
    hasAnyDiagnostics,
    countryMapeList,
    weightedMape,
    selectCountry
  }
}
