/**
 * useQuantDataSource - 统一量化数据源 Composable
 *
 * v2 重构：
 * - 新增 'auto' 模式（默认），走全链自动降级
 * - 各 pill 内联状态点（绿=可用，灰=不可用）
 * - 删除独立 xtquant 状态指示器（信息已内联到 pill）
 * - 支持 tushare 数据源
 * - 初始化时自动检测所有源状态
 *
 * 使用方式：
 * ```typescript
 * // 基础用法（因子分析）
 * const { activeDataSource, dataSources, switchDataSource } = useQuantDataSource()
 *
 * // 带 CSV 支持（回测）
 * const { ... } = useQuantDataSource({ allowCsv: true })
 *
 * // 带切换回调
 * const { ... } = useQuantDataSource({
 *   onSourceChange: (source) => clearData()
 * })
 * ```
 */
import { computed } from 'vue'
import { ElMessage } from '@/utils/element'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import { backtraderApi } from '@/api/quant/backtrader'
import { normalizeQuantDataSource, withApiDataSource } from '@/utils/quant-data-source'
import type { DataSource, SourceAvailability } from '@/types/quant-analysis'

export interface QuantDataSourceOptions {
  /** 是否允许 CSV 数据源 */
  allowCsv?: boolean
  /** 数据源切换时的回调 */
  onSourceChange?: (source: DataSource) => void
}

export interface DataSourceOption {
  key: DataSource
  label: string
  icon: string
  tooltip: string
  /** 可用性：available / unavailable / unchecked */
  availability: SourceAvailability
}

/**
 * 统一数据源 Composable
 */
export function useQuantDataSource(options: QuantDataSourceOptions = {}) {
  const dsStore = useQuantDataSourceStore()

  // ── Store 状态引用 ───────────────────────────────────────────────
  const activeDataSource = computed(() => dsStore.activeDataSource as DataSource)
  const sourcesAvailability = computed(() => dsStore.sourcesAvailability)

  // ── 可用数据源列表（动态，含内联状态）──────────────────────────
  const dataSources = computed<DataSourceOption[]>(() => {
    const sources: DataSourceOption[] = [
      {
        key: 'auto',
        label: 'Auto',
        icon: 'ri-magic-line',
        tooltip: '自动降级，按优先级依次尝试所有数据源（推荐）',
        availability: 'available' // auto 始终可用
      }
    ]

    // xtquant
    sources.push({
      key: 'xtquant',
      label: 'xtquant',
      icon: 'ri-links-line',
      tooltip: 'QMT 实盘行情，支持股票/期货/期权，需本地 QMT 客户端运行',
      availability: sourcesAvailability.value.xtquant ?? 'unchecked'
    })

    // akshare
    sources.push({
      key: 'akshare',
      label: 'akshare',
      icon: 'ri-database-2-line',
      tooltip: 'akshare 开源数据，支持 A 股历史行情',
      availability: sourcesAvailability.value.akshare ?? 'unchecked'
    })

    // tushare
    sources.push({
      key: 'tushare',
      label: 'tushare',
      icon: 'ri-bar-chart-box-line',
      tooltip: 'Tushare Pro 数据，需配置 Token',
      availability: sourcesAvailability.value.tushare ?? 'unchecked'
    })

    // CSV 数据源（可选）
    if (options.allowCsv) {
      sources.push({
        key: 'csv',
        label: 'CSV',
        icon: 'ri-file-chart-line',
        tooltip: '上传本地 CSV 文件，支持任意资产类型自定义数据',
        availability: 'available' // CSV 始终可用
      })
    }

    return sources
  })

  // ── 数据源切换 ───────────────────────────────────────────────────
  function switchDataSource(source: DataSource): boolean {
    // xtquant 不可用时不允许切换
    if (source === 'xtquant' && sourcesAvailability.value.xtquant !== 'available') {
      ElMessage.warning('xtquant 不可用，请先启动 QMT 客户端并完成连接检测')
      return false
    }

    // 更新 Store（单一事实源）
    dsStore.setActiveDataSource(source)

    // 触发回调
    options.onSourceChange?.(source)

    return true
  }

  // ── 数据源状态检测 ─────────────────────────────────────────────
  /**
   * 从后端获取所有数据源可用性状态
   */
  async function syncSourcesStatus(): Promise<void> {
    try {
      const result = await backtraderApi.getDataSourcesStatus()

      const newAvailability: Record<string, SourceAvailability> = {}
      for (const src of result.sources) {
        // easy_xt 和 xqshare 是内部源，映射到 xtquant 的可用性
        if (src.name === 'easy_xt' || src.name === 'xqshare') {
          // 不暴露给用户，但 xtquant 可用意味着这些内部源也可用
          continue
        }
        newAvailability[src.name] = src.available ? 'available' : 'unavailable'
      }

      dsStore.setSourcesAvailability(newAvailability)

      // 如果当前使用不可用的源，自动回退到 auto
      const current = activeDataSource.value
      if (current !== 'auto' && current !== 'csv') {
        const currentAvail = newAvailability[current]
        if (currentAvail === 'unavailable') {
          dsStore.setActiveDataSource('auto')
          ElMessage.warning(`${current} 数据源不可用，已切换为自动模式`)
          options.onSourceChange?.('auto')
        }
      }
    } catch (error) {
      // 检测失败时保持现有状态不变
      console.warn('[useQuantDataSource] syncSourcesStatus failed:', error)
    }
  }

  /** 兼容旧接口：检测 xtquant 连接状态 */
  async function syncXtquantStatus(): Promise<void> {
    await syncSourcesStatus()
  }

  // ── API 归一化 ───────────────────────────────────────────────────
  /**
   * 获取归一化后的数据源值（用于 API 请求）
   */
  const normalizedSource = computed(() => normalizeQuantDataSource(activeDataSource.value))

  /**
   * 为 API 请求 payload 添加数据源字段
   */
  function withDataSource<T extends Record<string, unknown>>(
    payload: T,
    field: 'source' | 'data_source' | 'prefer_source' = 'data_source'
  ): T {
    return withApiDataSource(payload, { field, currentSource: activeDataSource.value })
  }

  return {
    // 核心状态
    activeDataSource,
    sourcesAvailability,
    normalizedSource,

    // UI 配置
    dataSources,

    // 方法
    switchDataSource,
    syncSourcesStatus,
    syncXtquantStatus,
    withDataSource
  }
}

// ── 重新导出类型 ──────────────────────────────────────────────────────
export type { DataSource }
