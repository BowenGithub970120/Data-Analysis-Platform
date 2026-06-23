/**
 * 业务模块全局状态管理 (Composition API)
 * 用于管理跨组件的数据和设置
 *
 * 已从 Options API (state/getters/actions) 迁移到 Composition API
 * 与其他 stores (beef-crawler, beef-articles) 保持一致的风格
 */
import { defineStore } from 'pinia'
import { ref, reactive, computed, onUnmounted } from 'vue'
import { businessEventBus } from '@/logic/businessEventManager'

// ─── Interfaces ───────────────────────────────────────────────────────────────

export interface GlobalFilters {
  dateRange: [string, string] | null
  category: string
  location: string
  warehouse: string
  supplyType: string
}

export interface SystemSettings {
  // 数据源设置
  dataSource: 'supabase' | 'sqlite'

  // 自动刷新设置
  autoRefresh: boolean
  refreshInterval: number // 毫秒

  // 图表设置
  chartTheme: 'light' | 'dark'
  showMiniCharts: boolean
  chartAnimation: boolean

  // 表格设置
  defaultPageSize: number
  showRowNumber: boolean

  // 性能设置
  enableCache: boolean
  cacheExpiry: number // 分钟

  // 导出设置
  exportFormat: 'excel' | 'csv'
  exportMaxRows: number
}

export interface CachedData {
  products: Record<string, unknown>[]
  inventory: Record<string, unknown>[]
  statistics: Record<string, unknown> | Date | null
  lastUpdate: Date | null
}

// ─── 将定时器移出 Pinia state，避免序列化错误 ─────────────────────────────
let _refreshTimer: ReturnType<typeof setInterval> | null = null

// ─── 默认设置 ───────────────────────────────────────────────────────────────
const DEFAULT_SETTINGS: SystemSettings = {
  dataSource: 'supabase',
  autoRefresh: false,
  refreshInterval: 60000,
  chartTheme: 'light',
  showMiniCharts: true,
  chartAnimation: true,
  defaultPageSize: 20,
  showRowNumber: true,
  enableCache: true,
  cacheExpiry: 5,
  exportFormat: 'excel',
  exportMaxRows: 10000
}

export const useBusinessStore = defineStore(
  'business',
  () => {
    // ─── State ─────────────────────────────────────────────────────────────────
    const globalFilters = reactive<GlobalFilters>({
      dateRange: null,
      category: '',
      location: '',
      warehouse: '',
      supplyType: ''
    })

    const settings = reactive<SystemSettings>({ ...DEFAULT_SETTINGS })

    const cachedData = reactive<CachedData>({
      products: [],
      inventory: [],
      statistics: null,
      lastUpdate: null
    })

    // ─── Getters (computed) ────────────────────────────────────────────────────
    const isCacheExpired = computed<boolean>(() => {
      if (!cachedData.lastUpdate || !settings.enableCache) {
        return true
      }

      const now = new Date()
      const diff = now.getTime() - cachedData.lastUpdate.getTime()
      const expiryMs = settings.cacheExpiry * 60 * 1000

      return diff > expiryMs
    })

    const activeFilters = computed<Partial<GlobalFilters>>(() => {
      const filters: Partial<GlobalFilters> = {}

      if (globalFilters.dateRange) {
        filters.dateRange = globalFilters.dateRange
      }
      if (globalFilters.category) {
        filters.category = globalFilters.category
      }
      if (globalFilters.location) {
        filters.location = globalFilters.location
      }
      if (globalFilters.warehouse) {
        filters.warehouse = globalFilters.warehouse
      }
      if (globalFilters.supplyType) {
        filters.supplyType = globalFilters.supplyType
      }

      return filters
    })

    // ─── Actions ───────────────────────────────────────────────────────────────

    /**
     * 更新全局筛选条件
     */
    const updateFilters = (filters: Partial<GlobalFilters>) => {
      Object.assign(globalFilters, filters)

      // 筛选条件变化时清除缓存
      if (settings.enableCache) {
        clearCache()
      }
    }

    /**
     * 重置筛选条件
     */
    const resetFilters = () => {
      Object.assign(globalFilters, {
        dateRange: null,
        category: '',
        location: '',
        warehouse: '',
        supplyType: ''
      })
      clearCache()
    }

    /**
     * 更新系统设置
     */
    const updateSettings = (newSettings: Partial<SystemSettings>) => {
      Object.assign(settings, newSettings)

      // 如果自动刷新设置变化，重新启动定时器
      if ('autoRefresh' in newSettings || 'refreshInterval' in newSettings) {
        setupAutoRefresh()
      }
    }

    /**
     * 保存设置（由 Pinia persist 自动处理，此方法保留为空以兼容调用方）
     */
    const saveSettings = () => {
      // Pinia persist 插件会自动将 settings 持久化到 localStorage
    }

    /**
     * 从 localStorage 加载设置（由 Pinia persist 自动处理，此方法保留为空以兼容调用方）
     */
    const loadSettings = () => {
      // Pinia persist 插件会自动从 localStorage 恢复 settings
    }

    /**
     * 恢复默认设置
     */
    const resetSettings = () => {
      Object.assign(settings, DEFAULT_SETTINGS)
      setupAutoRefresh()
    }

    /**
     * 更新缓存数据（运行时缓存，不持久化到 localStorage）
     */
    const updateCache = (type: keyof CachedData, data: CachedData[keyof CachedData]) => {
      if (!settings.enableCache)
        return // eslint-disable-next-line @typescript-eslint/no-explicit-any -- reactive indexed assignment type narrowing
      ;(cachedData as any)[type] = data
      cachedData.lastUpdate = new Date()
    }

    /**
     * 获取缓存数据（运行时缓存）
     */
    const getCache = (type: keyof CachedData): CachedData[keyof CachedData] => {
      if (!settings.enableCache || isCacheExpired.value) {
        return null
      }

      return cachedData[type]
    }

    /**
     * 清除缓存
     */
    const clearCache = () => {
      cachedData.products = []
      cachedData.inventory = []
      cachedData.statistics = null
      cachedData.lastUpdate = null
    }

    /**
     * 设置自动刷新
     */
    const setupAutoRefresh = () => {
      // 清除现有定时器
      if (_refreshTimer) {
        clearInterval(_refreshTimer)
        _refreshTimer = null
      }

      // 如果启用自动刷新，创建新定时器
      if (settings.autoRefresh) {
        _refreshTimer = setInterval(() => {
          // 触发自定义事件，通知各组件刷新数据
          businessEventBus.emit('business:auto-refresh')
        }, settings.refreshInterval)
      }
    }

    /**
     * 停止自动刷新
     */
    const stopAutoRefresh = () => {
      if (_refreshTimer) {
        clearInterval(_refreshTimer)
        _refreshTimer = null
      }
    }

    /**
     * 初始化
     */
    const init = () => {
      loadSettings()
      setupAutoRefresh()
    }

    /**
     * 销毁
     */
    const destroy = () => {
      stopAutoRefresh()
    }

    // ─── 生命周期 ──────────────────────────────────────────────────────────────
    // 组件卸载时自动清理
    onUnmounted(() => {
      destroy()
    })

    // ─── 初始化 ────────────────────────────────────────────────────────────────
    setupAutoRefresh()

    // ─── 返回所有 state 和 actions ───────────────────────────────────────────
    return {
      // state
      globalFilters,
      settings,
      cachedData,

      // getters
      isCacheExpired,
      activeFilters,

      // actions
      updateFilters,
      resetFilters,
      updateSettings,
      saveSettings,
      loadSettings,
      resetSettings,
      updateCache,
      getCache,
      clearCache,
      setupAutoRefresh,
      stopAutoRefresh,
      init,
      destroy
    }
  },
  {
    persist: {
      pick: ['settings']
    }
  }
)
