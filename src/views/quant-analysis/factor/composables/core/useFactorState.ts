// ── useFactorState.ts ─────────────────────────────────────────────────────────
// 页面级共享状态层（v2.0 精简版）
// 仅保留 index.vue 需要的跨模式共享状态
// 各模块内部状态已迁移至 useSingleFactor / useMultiFactor / useOrthogonal
// v2.0 新增：activeModule 现在映射到 RESEARCH_MODES，编辑器降级为抽屉
// =============================================================================

import { ref, computed } from 'vue'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import { useQuantFactorStore } from '@/store/modules/quant-factor'
import { factorApi } from '@/api/quant/factor'
import type { FactorCatalogItem } from '@/api/quant/factor'
import { FACTOR_CATALOG } from '@/constants/factor-catalog'
import { ASSET_TYPES, RESEARCH_MODES } from '@/views/quant-analysis/factor/constants/factor-ui'

// ── Store 接入（lazy 初始化，避免模块顶层调用） ──────────────────────────────
let _dsStore: ReturnType<typeof useQuantDataSourceStore> | null = null
let _factorSubStore: ReturnType<typeof useQuantFactorStore> | null = null
function getDsStore() {
  if (!_dsStore) _dsStore = useQuantDataSourceStore()
  return _dsStore
}
function getFactorSubStore() {
  if (!_factorSubStore) _factorSubStore = useQuantFactorStore()
  return _factorSubStore
}

// ── 页面级共享状态 ───────────────────────────────────────────────────────────

/**
 * 当前激活的研究模式（v2.0：'single' | 'crossSection' | 'factorModel' | ...）
 * @deprecated 请直接使用 useGlobalParams().state.activeMode（双向同步）
 */
export const activeModule = ref<string>('single')

/** 是否显示因子库抽屉 */
export const showFactorLibrary = ref(false)

// ── 共享因子目录（单例） ─────────────────────────────────────────────────────

/** 因子目录（单例，所有域共享） */
export const factorCatalog = ref<FactorCatalogItem[]>([...FACTOR_CATALOG])

/** 已实现因子列表（computed，所有域共享） */
export const factorList = computed(() =>
  factorCatalog.value.map((f, index) => ({
    ...f,
    value: f.value || `factor_${index}`,
    label: f.label || `因子 ${index + 1}`
  }))
)

/** 因子目录标签 */
export const factorCatalogLabel = computed(
  () => `因子目录（共 ${factorList.value.length} / ${factorCatalog.value.length}）`
)

/** 加载远程因子目录（单例，所有域共享） */
export async function loadFactorCatalog() {
  try {
    const catalog = await factorApi.getCatalog()
    if (Array.isArray(catalog.items) && catalog.items.length > 0) {
      factorCatalog.value = catalog.items
    }
  } catch (error: unknown) {
    console.error('[useFactorState->catalog] error:', error)
    // 保持默认目录
  }
  // 通知消费方刷新（目录面板、全局参数栏等）
  catalogVersion.value++
}

/** 因子目录版本号（每次 loadFactorCatalog 递增，消费方 watch 此值触发刷新） */
export const catalogVersion = ref(0)

// ── 简单 computed ────────────────────────────────────────────────────────────

export const activeAsset = computed(() => getDsStore().activeAsset)
export const sharedFactorLibrary = computed(() => getFactorSubStore().factorLibrary)

// ── 常量 Re-export ──────────────────────────────────────────────────────────
export {
  ASSET_TYPES,
  RESEARCH_MODES,
  // MODULE_TABS 向后兼容别名（v1.0 代码不报错）
  RESEARCH_MODES as MODULE_TABS
}

// ── Composable 入口 ─────────────────────────────────────────────────────────
export function useFactorState() {
  return {
    activeModule,
    showFactorLibrary,
    activeAsset,
    sharedFactorLibrary,
    factorCatalog,
    factorList,
    factorCatalogLabel,
    loadFactorCatalog,
    catalogVersion,
    ASSET_TYPES,
    RESEARCH_MODES,
    MODULE_TABS: RESEARCH_MODES
  }
}
