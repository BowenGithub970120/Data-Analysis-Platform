/**
 * 通用 Hooks / Composables
 * ========================
 * 本目录导出跨业务域的通用组合式函数，不绑定具体业务逻辑。
 *
 * 分层约定：
 *   hooks/                -> 通用基础 composable（跨域复用，不绑定具体业务）
 *   composables/          -> 业务级共享 composable（跨页面复用，绑定特定业务域）
 *   views/[module]/composables/ -> 页面级 composable（仅在特定页面/功能内使用）
 */

// 登录
export { useLogin } from './useLogin'

// 权限
export { usePermission } from './usePermission'

// 通用功能集合
export { useCommon } from './core/useCommon'

// 应用模式
export { useAppMode } from './core/useAppMode'

// 认证信息
export { useAuth } from './core/useAuth'

// 表格数据管理
export { useTable } from './core/useTable'

// 表格列配置
export { useTableColumns } from './core/useTableColumns'

// 主题
export { useTheme } from './core/useTheme'

// 礼花 + 文字滚动
export { useCeremony } from './core/useCeremony'

// 顶栏快速入口
export { useFastEnter } from './core/useFastEnter'

// 顶栏功能管理
export { useHeaderBar } from './core/useHeaderBar'

// 图表
export { useChart, useChartComponent, useChartOps } from './core/useChart'

// 布局高度
export { useLayoutHeight, useAutoLayoutHeight } from './core/useLayoutHeight'

// 图片预览
export { useImageViewer } from './core/useImageViewer'

// Supabase
export { useSupabase } from './core/useSupabase'

// 多图表统一生命周期
export { useMultiChart } from './core/useMultiChart'

// 库存图表
export { useInventoryChart } from './core/useInventoryChart'

// 表格高度
export { useTableHeight } from './core/useTableHeight'

// 按钮权限
export { useButtonPermission } from './core/useButtonPermission'

// 字段权限
export { useFieldPerm } from './core/useFieldPerm'
export { useFormFieldPerm } from './core/use-field-perm'
