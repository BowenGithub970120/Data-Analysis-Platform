/**
 * 按钮权限统一模型的共享基础：三项配置结构类型 + 按钮中文名映射表。
 *
 * 拆分自原 `button-permissions.ts`（1386 行，超出前端架构门禁 1000 行上限）。
 * 本模块不含任何逻辑，只被其余子模块依赖，不依赖任何子模块。
 */

export interface UnifiedButtonPermissionItem {
  key: string
  label: string
  icon: string
}

export interface UnifiedButtonPermissionGroup {
  key: string
  label: string
  buttons: UnifiedButtonPermissionItem[]
}

export interface UnifiedButtonPermissionModule {
  key: string
  label: string
  groups: UnifiedButtonPermissionGroup[]
}

export const defaultButtonIcon = 'ri:checkbox-blank-circle-line'
export const BUTTON_LABEL_MAP: Record<string, string> = {
  article: '文章管理',
  'article:list': '文章列表',
  'article:category': '分类管理',
  'article:tag': '标签管理',
  'article:recycle': '回收站',
  system: '系统管理',
  'iam:role': '角色管理',
  'iam:user': '用户管理',
  'iam:menu': '菜单管理',
  'iam:dept': '部门管理',
  'iam:notification': '通知管理',
  data: '数据中心',
  'data:dict': '字典管理',
  'data:basedata': '基础数据',
  'data:attachment': '附件管理',
  monitor: '监控管理',
  'monitor:ip': 'IP白名单',
  'monitor:logs': '日志管理',
  'market-analysis': '市场分析',
  'market-data': '行情数据',
  'market-analysis:customs-database': '海关数据库',
  'business-analysis': '经营分析',
  'customer-analysis': '客户分析',
  'quant-analysis': '量化分析'
}
