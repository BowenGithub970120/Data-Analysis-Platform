/**
 * Element Plus 服务函数按需导入（支持 tree-shaking）
 *
 * 所有服务函数均从子路径导入，避免打包完整的 element-plus 主入口。
 * 组件请继续使用 AutoImport + ElementPlusResolver 自动导入。
 */

// ES Module 子路径（对应 element-plus 实际文件结构 es/components/<name>/index.mjs）
export { ElMessage } from 'element-plus/es/components/message/index.mjs'
export { ElMessageBox } from 'element-plus/es/components/message-box/index.mjs'
export { ElNotification } from 'element-plus/es/components/notification/index.mjs'
export { ElLoading } from 'element-plus/es/components/loading/index.mjs'

// 类型导出（从主入口导出类型不会增加 bundle 体积，仅用于 TypeScript 检查）
export type {
  UploadFile,
  FormInstance,
  FormRules,
  FormItemRule,
  TagProps,
  TabPaneName,
  ButtonType,
  ComponentSize,
  CheckboxValueType,
  RadioGroupProps,
  DialogEmits,
  ScrollbarInstance,
  ImageViewerProps
} from 'element-plus'
