/**
 * 牛全球行情分析 Pinia Store
 *
 * 管理全局显示日期范围 + 各 Tab（国家/气候）的数据状态。
 * 持久化到 localStorage 的是日期范围（不是数据），切换 Tab 时保持日期范围。
 */
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import type { OuterTabName } from '@/types/cattle-global'
import type { BrazilAggregatedData } from '@/types/cattle-global/brazil'
import type { CountryAggregatedData } from '@/types/cattle-global/country'
import type { ClimateData } from '@/types/cattle-global/climate'
import type { GlobalAggregatedData } from '@/types/cattle-global/global'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
import type { ShippingDashboardData, ShippingDashboardDataV2 } from '@/types/shipping'

/**
 * Dashboard 数据联合类型 —— 各 Tab loader 返回的具体类型之一。
 *
 * - ArgentinaDashboardData: 阿根廷 Tab
 * - BrazilAggregatedData: 巴西 Tab
 * - CountryAggregatedData: 乌拉圭/美国/加拿大/澳大利亚/新西兰/欧盟 Tab
 * - ClimateData: 气候 / 牧区 Tab
 * - GlobalAggregatedData: 全球供需平衡表 Tab
 * - ShippingDashboardData / ShippingDashboardDataV2: 海运运价 Tab
 * - null: 加载失败或未加载
 */
export type DashboardData =
  | ArgentinaDashboardData
  | BrazilAggregatedData
  | CountryAggregatedData
  | AustraliaDashboardData
  | ClimateData
  | GlobalAggregatedData
  | ShippingDashboardData
  | ShippingDashboardDataV2
  | null

/** Tab loader 函数签名 */
export type DashboardLoader = (
  dateStart: string | null,
  dateEnd: string | null
) => Promise<DashboardData>

/** loader 注册表（由 dashboard-loaders.ts 在运行时注入，避免循环依赖） */
const _loaderRegistry = new Map<OuterTabName, DashboardLoader>()

/** 注册某个 tab 的 loader（在 dashboard-loaders.ts 导入 store 时调用） */
export function registerDashboardLoader(tab: OuterTabName, loader: DashboardLoader): void {
  _loaderRegistry.set(tab, loader)
}

/** @internal 仅用于测试断言 */
export function __getRegistry(): Array<{ tab: string; loader: DashboardLoader }> {
  return Array.from(_loaderRegistry.entries()).map(([tab, loader]) => ({ tab, loader }))
}

/**
 * 缓存 TTL（毫秒），从环境变量 VITE_CG_CACHE_TTL_MS 读取，默认 5 分钟。
 * 超时后缓存自动失效，下次 loadTabData 走正常加载流程。
 */
const CACHE_TTL_MS = Number(import.meta.env.VITE_CG_CACHE_TTL_MS) || 5 * 60 * 1000

export const useCattleGlobalStore = defineStore(
  'cattleGlobal',
  () => {
    /** 显示日期范围起始（YYYY-MM-DD） */
    const displayDateStart = ref<string | null>(null)
    /** 显示日期范围结束（YYYY-MM-DD） */
    const displayDateEnd = ref<string | null>(null)

    // ── 各 Tab 数据状态（按 tab 缓存） ──

    const dashboardData = reactive<Partial<Record<OuterTabName, DashboardData>>>({})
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
      // 缓存存在时检查 TTL，超时则置 null 使其走正常加载流程
      if (!opts.force && dashboardData[tab] != null) {
        const ts = dashboardTimestamp[tab]
        if (ts) {
          const age = Date.now() - new Date(ts).getTime()
          if (age < CACHE_TTL_MS) return
          // TTL 过期：清除缓存，走下方正常加载
          dashboardData[tab] = null
        } else {
          // 无 timestamp 的旧缓存视为过期，需重新加载
          dashboardData[tab] = null
        }
      }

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
      } catch (e: unknown) {
        dashboardError[tab] = e instanceof Error ? e.message : '数据加载失败'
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

    /**
     * 清除所有 Dashboard 缓存（P2-1: 采集完成后主动失效）。
     *
     * 在 WebSocket onAllCompleted 回调中调用，
     * 避免用户需等 5 分钟 TTL 过期才能看到新数据。
     * 不清除 displayDateStart/displayDateEnd（日期范围保持用户选择）。
     */
    function clearDashboardCache(): void {
      Object.keys(dashboardData).forEach((key) => {
        delete dashboardData[key as OuterTabName]
        delete dashboardLoading[key as OuterTabName]
        delete dashboardError[key as OuterTabName]
        delete dashboardTimestamp[key as OuterTabName]
      })
    }

    return {
      displayDateStart,
      displayDateEnd,
      dashboardData,
      dashboardLoading,
      dashboardError,
      dashboardTimestamp,
      loadTabData,
      clearTabData,
      clearDashboardCache
    }
  },
  {
    persist: {
      pick: ['displayDateStart', 'displayDateEnd']
    }
  }
)
