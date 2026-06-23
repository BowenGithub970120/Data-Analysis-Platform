/**
 * 数据源子 Store — 管理当前资产类型、数据源、各数据源可用性状态
 *
 * 重构说明（v2）：
 * - DataSource 类型扩展为 'auto' | 'xtquant' | 'akshare' | 'tushare' | 'csv'
 * - 默认 activeDataSource 从 'akshare' 改为 'auto'（走全链自动降级）
 * - 新增 sourcesAvailability 管理各源可用性状态
 * - xtquant 状态保留兼容（映射到 sourcesAvailability.xtquant）
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type {
  AssetType,
  DataSource,
  SourceAvailability,
  XtquantStatus
} from '@/types/quant-analysis'

/** 前端可见的数据源（easy_xt / xqshare 不暴露给用户） */
export const VISIBLE_SOURCES: DataSource[] = ['auto', 'xtquant', 'akshare', 'tushare', 'csv']

export const useQuantDataSourceStore = defineStore(
  'quantDataSource',
  () => {
    const activeAsset = ref<AssetType>('stock')
    const activeDataSource = ref<DataSource>('auto')
    const csvPath = ref<string | undefined>(undefined)

    // ── 各数据源可用性 ─────────────────────────────────────────────────
    const sourcesAvailability = ref<Record<string, SourceAvailability>>({
      xtquant: 'unchecked',
      akshare: 'unchecked',
      tushare: 'unchecked'
    })

    // ── xtquant 兼容（映射到 sourcesAvailability）─────────────────────
    const xtquantStatus = computed<XtquantStatus>(() => {
      const avail = sourcesAvailability.value.xtquant
      if (avail === 'available') return 'connected'
      if (avail === 'unavailable') return 'disconnected'
      return 'unknown'
    })
    const xtquantMessage = ref('')
    const canUseXtquant = computed(() => sourcesAvailability.value.xtquant === 'available')
    const isUsingXtquant = computed(
      () => activeDataSource.value === 'xtquant' && canUseXtquant.value
    )

    // ── 设置器 ─────────────────────────────────────────────────────────
    const setActiveAsset = (asset: AssetType) => {
      activeAsset.value = asset
    }

    const setActiveDataSource = (source: DataSource) => {
      activeDataSource.value = source
      // xtquant 不可用时不允许选它
      if (source === 'xtquant' && !canUseXtquant.value) {
        activeDataSource.value = 'auto'
      }
      // 非 CSV 模式时清空 csvPath
      if (source !== 'csv') {
        csvPath.value = undefined
      }
    }

    const setSourceAvailability = (source: string, availability: SourceAvailability) => {
      sourcesAvailability.value = {
        ...sourcesAvailability.value,
        [source]: availability
      }
    }

    /** 批量设置数据源可用性 */
    const setSourcesAvailability = (statuses: Record<string, SourceAvailability>) => {
      sourcesAvailability.value = { ...sourcesAvailability.value, ...statuses }
    }

    /** 兼容旧接口 */
    const setXtquantStatus = (status: XtquantStatus, message?: string) => {
      xtquantMessage.value = message || ''
      const avail: SourceAvailability =
        status === 'connected'
          ? 'available'
          : status === 'disconnected'
            ? 'unavailable'
            : 'unchecked'
      setSourceAvailability('xtquant', avail)
      // xtquant 断连时自动回退
      if (status === 'disconnected' && activeDataSource.value === 'xtquant') {
        activeDataSource.value = 'auto'
      }
    }

    return {
      activeAsset,
      activeDataSource,
      csvPath,
      sourcesAvailability,
      // xtquant 兼容
      xtquantStatus,
      xtquantMessage,
      canUseXtquant,
      isUsingXtquant,
      // 设置器
      setActiveAsset,
      setActiveDataSource,
      setSourceAvailability,
      setSourcesAvailability,
      setXtquantStatus
    }
  },
  {
    persist: {
      pick: ['activeAsset', 'activeDataSource']
    }
  }
)
