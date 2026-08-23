/**
 * useBacktestDataSource
 * 职责：资产类型切换 / 数据源管理（复用 useQuantDataSource）
 *
 * 重构说明（v2）：
 * - 统一使用 useQuantDataSource v2（auto 模式 + 内联状态）
 * - 保留 localDataSource ref 以保持与 index.vue 的接口兼容
 * - 资产类型逻辑保留在此处（useQuantDataSource 不管理资产类型）
 */
import { computed, ref, watch } from 'vue'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import { useQuantDataSource } from '@/composables/useQuantDataSource'
import type { AssetType, DataSource } from '@/types/quant-analysis'

export function useBacktestDataSource() {
  const dsStore = useQuantDataSourceStore()
  const activeAsset = computed(() => dsStore.activeAsset)
  const syncingSources = ref(false)

  // ── 复用统一数据源 composable ────────────────────────────────
  const {
    activeDataSource,
    dataSources: quantDataSources,
    switchDataSource: quantSwitchDataSource,
    syncSourcesStatus,
    sourcesAvailability
  } = useQuantDataSource({
    allowCsv: true,
    onSourceChange: () => {
      // 数据源切换时清空数据（由调用方通过 switchDataSource 回调处理）
    }
  })

  // ── 本地数据源 ref（保持与 index.vue 的接口兼容）────────────
  const localDataSource = ref<DataSource>(activeDataSource.value)
  watch(activeDataSource, (val) => {
    localDataSource.value = val
  })
  watch(localDataSource, (val) => {
    if (val !== activeDataSource.value) dsStore.setActiveDataSource(val)
  })

  // ── 资产类型 ─────────────────────────────────────────────────
  const assetTypes = [
    {
      key: 'stock' as AssetType,
      label: '股票',
      icon: 'ri-stock-line',
      hint: '支持 A 股沪深市场，含 ETF、指数。数据源：auto / xtquant / akshare / tushare / CSV。'
    },
    {
      key: 'futures' as AssetType,
      label: '期货',
      icon: 'ri-exchange-funds-line',
      hint: '支持商品期货、股指期货、国债期货。保证金制度，T+0 交易，注意展期管理。'
    },
    {
      key: 'options' as AssetType,
      label: '期权',
      icon: 'ri-option-line',
      tag: 'Beta',
      hint: '支持股票期权（50ETF/300ETF）、商品期权。需关注隐含波动率与 Greeks 指标。'
    }
  ]

  const currentAssetMeta = computed(
    () => assetTypes.find((item) => item.key === activeAsset.value) ?? assetTypes[0]
  )

  const switchAsset = (key: AssetType, onClear: () => void) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    dsStore.setActiveAsset(key as any)
    onClear()
  }

  // ── 数据源切换（包装 quantSwitchDataSource，加入 onClear 回调）──
  const switchDataSource = (key: DataSource, onClear: () => void) => {
    const success = quantSwitchDataSource(key)
    if (success) {
      onClear()
    }
  }

  // ── 状态检测（包装，含加载状态）────────────────────────────────
  const syncSourcesStatusWrapped = async () => {
    syncingSources.value = true
    try {
      await syncSourcesStatus()
    } finally {
      syncingSources.value = false
    }
  }

  return {
    // 资产
    assetTypes,
    activeAsset,
    currentAssetMeta,
    switchAsset,
    // 数据源
    localDataSource,
    dataSources: quantDataSources,
    sourcesAvailability,
    switchDataSource,
    // 状态检测
    syncingSources,
    syncSourcesStatus: syncSourcesStatusWrapped
  }
}
