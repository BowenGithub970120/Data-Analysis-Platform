/**
 * 通用 Composables
 * ===============
 * 本目录导出跨业务域的通用组合式函数，不绑定具体业务逻辑。
 *
 * Vue 3 项目统一使用 composables/ 目录存放组合式函数。
 *
 * 使用方式：
 *   // 推荐：按需导入（Tree-shaking 友好）
 *   import { useTable } from '@/composables/useTable'
 *
 *   // 便捷：统一入口导入（多函数场景）
 *   import { useTable, useChart } from '@/composables'
 */

// ===== 认证与权限 =====
export { useLogin } from './useLogin'
export { usePermission } from './usePermission'
export { useAuth } from './useAuth'
export { useButtonPermission } from './useButtonPermission'
export { useFieldPerm } from './useFieldPerm'
export { useFormFieldPerm } from './use-field-perm'
export { useAppMode } from './useAppMode'

// ===== 表格与数据 =====
export { useTable } from './useTable'
export { useTableColumns } from './useTableColumns'
export { useTableHeight } from './useTableHeight'

// ===== 图表 =====
export { useChart, useChartComponent, useChartOps } from './useChart'
export { useMultiChart } from './useMultiChart'
export { useInventoryChart } from './useInventoryChart'
export { useECharts } from './useECharts'

// ===== 布局与 UI =====
export { useTheme, initializeTheme } from './useTheme'
export { useLayoutHeight, useAutoLayoutHeight } from './useLayoutHeight'
export { useBreakpoints } from './useBreakpoints'
export {
  useResponsive,
  isMobileDevice,
  BREAKPOINTS as RESPONSIVE_BREAKPOINTS
} from './useResponsive'
export { useCommon } from './useCommon'
export { useCeremony } from './useCeremony'
export { useFastEnter } from './useFastEnter'
export { useHeaderBar } from './useHeaderBar'
export { useImageViewer } from './useImageViewer'
export { useScrollHint } from './useScrollHint'

// ===== 数据存储 =====
export { useSupabase } from './useSupabase'
export { useStorage } from './useStorage'
export type { UseStorageOptions, UseStorageReturn } from './useStorage'

// ===== 业务级共享 =====
export { useMenuBadge } from './useMenuBadge'
export { useCrawlProgress } from './useCrawlProgress'
export type { SpiderProgressInfo, VisibleSpiderProgressItem } from './useCrawlProgress'
export {
  useCrawlerPolling,
  CRAWLER_POLL_INTERVAL_MS,
  calcDuration,
  formatDuration
} from './useCrawlerPolling'
export type { SpiderProgressEntry, CrawlProgressState } from './useCrawlerPolling'
export { useMarketFilters } from './useMarketFilters'
export type { FilterOptions, MarketDataSource, ImportDataSheet } from './marketFilterTypes'
export { useQuantDataSource } from './useQuantDataSource'
export type { QuantDataSourceOptions, DataSourceOption } from './useQuantDataSource'
