// ── useFactorActions.ts ─────────────────────────────────────────────────────
// 动作层（精简版）：仅保留页面级操作和转发
// 各模块内部操作已迁移至 useSingleFactor / useMultiFactor / useOrthogonal
// =============================================================================

import { ElMessage } from '@/utils/element'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import { useQuantDataSource } from '@/composables/useQuantDataSource'
import {
  params as singleParams,
  loadData as singleLoadData,
  clearData as singleClearData
} from '../analysis/useSingleFactor'
import { multiParams, alphaParams, loadSymbolOptions } from '../analysis/useMultiFactor'
import { activeModule, activeAsset, loadFactorCatalog } from '../core/useFactorState'

const { activeDataSource } = useQuantDataSource()

// ── 标的选项加载（转发到 useMultiFactor）──────────────────────────────────
export { loadSymbolOptions } from '../analysis/useMultiFactor'

// ── 因子目录加载（转发到 useFactorState 单例）─────────────────────────────
export { loadFactorCatalog } from '../core/useFactorState'

// ── 数据源切换 ─────────────────────────────────────────────────────────────
export function onSourceChange(val: 'auto' | 'xtquant' | 'akshare' | 'tushare' | 'csv') {
  const dsStore = useQuantDataSourceStore()
  if (val === 'xtquant' && dsStore.sourcesAvailability.xtquant !== 'available') {
    dsStore.setActiveDataSource('auto')
    ElMessage.warning('xtquant 不可用，已自动切换到 Auto 模式')
    singleClearData()
    return
  }
  dsStore.setActiveDataSource(val)
  singleClearData()
}

// ── 资产切换 ───────────────────────────────────────────────────────────────
export function switchAsset(key: 'stock' | 'futures' | 'options') {
  useQuantDataSourceStore().setActiveAsset(key)
  singleClearData()
  multiParams.symbols.splice(0)
  alphaParams.symbols.splice(0)
}

// ── 因子库回调 ──────────────────────────────────────────────────────────────
export function handleSelectFactor(factor: {
  id?: string
  name?: string
  factorName?: string
  value?: string
}) {
  const name = factor.factorName || factor.value || factor.name || ''

  if (activeModule.value === 'multi') {
    if (name && !multiParams.selectedFactors.includes(name)) {
      multiParams.selectedFactors.push(name)
      multiParams.selectionSourceMap[name] = 'library'
    }
  } else {
    singleParams.factorName = name || singleParams.factorName
    singleLoadData()
  }
}

// ── Watch + Lifecycle ─────────────────────────────────────────────────────
import { watch, onMounted, onBeforeUnmount } from 'vue'
import { handleResize as singleResize } from '../analysis/useSingleFactor'
import { handleResize as multiResize } from '../analysis/useMultiFactor'
import { handleResize as orthogonalResize } from '../analysis/useOrthogonal'

/** 统一 resize 所有模块的图表 */
function handleResize() {
  singleResize()
  multiResize()
  orthogonalResize()
}

export function setupWatchers() {
  watch(
    activeAsset,
    () => {
      loadSymbolOptions()
    },
    { immediate: true }
  )
}

export function setupLifecycle() {
  onMounted(() => {
    window.addEventListener('resize', handleResize)
    loadFactorCatalog()
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize)
  })
}

// ── xtquant 状态同步（转发）────────────────────────────────────────────────
export async function syncXtquantStatus() {
  const { syncXtquantStatus: sync } = useQuantDataSource()
  return sync()
}
