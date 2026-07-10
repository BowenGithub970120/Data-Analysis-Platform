/**
 * 牛全球行情分析 Pinia Store
 *
 * 管理全局显示日期范围 + 各 Tab（国家/气候）的数据状态。
 * 持久化到 localStorage 的是日期范围（不是数据），切换 Tab 时保持日期范围。
 */
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import type { OuterTabName } from '@/types/cattle-global'

/** Tab loader 函数签名 */
export type DashboardLoader = (dateStart: string | null, dateEnd: string | null) => Promise<any>

/** loader 注册表（由 dashboard-loaders.ts 在运行时注入，避免循环依赖） */
const _loaderRegistry = new Map<OuterTabName, DashboardLoader>()

/** 注册某个 tab 的 loader（在 dashboard-loaders.ts 导入 store 时调用） */
export function registerDashboardLoader(tab: OuterTabName, loader: DashboardLoader): void {
  _loaderRegistry.set(tab, loader)
}

export const useCattleGlobalStore = defineStore(
  'cattleGlobal',
  () => {
    /** 显示日期范围起始（YYYY-MM-DD） */
    const displayDateStart = ref<string | null>(null)
    /** 显示日期范围结束（YYYY-MM-DD） */
    const displayDateEnd = ref<string | null>(null)

    // ── 各 Tab 数据状态（按 tab 缓存） ──

    const dashboardData = reactive<Partial<Record<OuterTabName, any>>>({})
    const dashboardLoading = reactive<Partial<Record<OuterTabName, boolean>>>({})
    const dashboardError = reactive<Partial<Record<OuterTabName, string | null>>>({})
    const dashboardTimestamp = reactive<Partial<Record<OuterTabName, string | null>>>({})

    /**
     * 加载指定 tab 的数据
     * - 默认走缓存：若 dashboardData[tab] 已存在则直接返回
     * - 传 { force: true } 强制重新加载
     * - 加载期间 dashboardLoading[tab] = true，错误信息写入 dashboardError[tab]
     */
    async function loadTabData(tab: OuterTabName, opts: { force?: boolean } = {}): Promise<void> {
      if (!opts.force && dashboardData[tab] != null) return

      const loader = _loaderRegistry.get(tab)
      if (!loader) {
        dashboardError[tab] = `未注册 loader: ${tab}`
        return
      }

      dashboardLoading[tab] = true
      dashboardError[tab] = null
      try {
        dashboardData[tab] = await loader(displayDateStart.value, displayDateEnd.value)
        dashboardTimestamp[tab] = new Date().toISOString()
      } catch (e: any) {
        dashboardError[tab] = e?.message || '数据加载失败'
        dashboardData[tab] = null
      } finally {
        dashboardLoading[tab] = false
      }
    }

    /** 清除指定 tab 的缓存 */
    function clearTabData(tab: OuterTabName): void {
      delete dashboardData[tab]
      delete dashboardLoading[tab]
      delete dashboardError[tab]
      delete dashboardTimestamp[tab]
    }

    return {
      displayDateStart,
      displayDateEnd,
      dashboardData,
      dashboardLoading,
      dashboardError,
      dashboardTimestamp,
      loadTabData,
      clearTabData
    }
  },
  {
    persist: {
      pick: ['displayDateStart', 'displayDateEnd']
    }
  }
)
