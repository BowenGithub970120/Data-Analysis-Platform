/**
 * 通用 Hooks / Composables（兼容层）
 * ================================
 * 本目录已统一迁移至 src/composables/，此处仅作为向后兼容的 re-export 层。
 *
 * 新代码请直接从 @/composables/ 导入，避免使用 @/hooks。
 *
 * 历史分层约定（已弃用）：
 *   hooks/                -> 通用基础 composable（跨域复用，不绑定具体业务）
 *   composables/          -> 业务级共享 composable（跨页面复用，绑定特定业务域）
 *   views/[module]/composables/ -> 页面级 composable（仅在特定页面/功能内使用）
 *
 * 新约定：所有组合式函数统一放在 composables/ 目录下。
 */

// 登录
export { useLogin } from '@/composables/useLogin'

// 权限
export { usePermission } from '@/composables/usePermission'

// 通用功能集合
export { useCommon } from '@/composables/useCommon'

// 应用模式
export { useAppMode } from '@/composables/useAppMode'

// 认证信息
export { useAuth } from '@/composables/useAuth'

// 表格数据管理
export { useTable } from '@/composables/useTable'

// 表格列配置
export { useTableColumns } from '@/composables/useTableColumns'

// 主题
export { useTheme } from '@/composables/useTheme'

// 礼花 + 文字滚动
export { useCeremony } from '@/composables/useCeremony'

// 顶栏快速入口
export { useFastEnter } from '@/composables/useFastEnter'

// 顶栏功能管理
export { useHeaderBar } from '@/composables/useHeaderBar'

// 图表
export { useChart, useChartComponent, useChartOps } from '@/composables/useChart'

// 布局高度
export { useLayoutHeight, useAutoLayoutHeight } from '@/composables/useLayoutHeight'

// 图片预览
export { useImageViewer } from '@/composables/useImageViewer'

// Supabase
export { useSupabase } from '@/composables/useSupabase'

// 多图表统一生命周期
export { useMultiChart } from '@/composables/useMultiChart'

// 库存图表
export { useInventoryChart } from '@/composables/useInventoryChart'

// 表格高度
export { useTableHeight } from '@/composables/useTableHeight'

// 按钮权限
export { useButtonPermission } from '@/composables/useButtonPermission'

// 字段权限
export { useFieldPerm } from '@/composables/useFieldPerm'
export { useFormFieldPerm } from '@/composables/use-field-perm'
