/**
 * 代码生成器 API - 连接 FastAPI 后端
 * 使用 createApi 模式调用 /api/v1/code-gen/* 端点
 *
 * 重要：api-base.ts 会自动提取响应中的 data 字段
 * 如果后端返回 { data: [...], success: true }
 * 则 api.get<T>() 的返回值就是 T（已经是 data 字段的值）
 */

import { createApi } from '@/utils/http/api-base'

// API 客户端 - 连接 FastAPI 后端
const api = createApi('/api/v1/code-gen')

// ==================== 类型定义 ====================

/** 数据库表信息 */
export interface TableSelectItem {
  table_name?: string
  name?: string
  [key: string]: unknown
}

/** 数据库字段信息 */
export interface ColumnItem {
  name: string
  db_type?: string
  dbType?: string
  comment?: string
  column_comment?: string
  go_type?: string
  goType?: string
  ts_type?: string
  tsType?: string
  ordinal_position?: number
  is_pk?: number | null
  isPk?: number | null
  is_list?: number | null
  is_edit?: number | null
  is_query?: number | null
  is_required?: number | null
  design_type?: string
  designType?: string
  form_type?: string
  formType?: string
  id?: number
  _tableProps?: Record<string, unknown>
  _formProps?: Record<string, unknown>
  [key: string]: unknown
}

/** 字段配置 */
export interface ColumnConfig {
  name: string
  comment?: string
  dbType?: string
  goType?: string
  tsType?: string
  designType?: string
  formType?: string
  isPk?: number | null
  isList?: number | null
  isEdit?: number | null
  isQuery?: number | null
  isRequired?: number | null
  id?: number
  _tableProps?: {
    render?: string
    operator?: string
    sortable?: string
  }
  _formProps?: Record<string, unknown> | null
  [key: string]: unknown
}

/** 生成配置项 */
export interface GenCodeConfig {
  id: string
  table_name?: string
  tableName?: string
  table_comment?: string
  tableComment?: string
  [key: string]: unknown
}

/** 生成配置列表响应 */
export interface GenCodeListResponse {
  list: GenCodeConfig[]
  total: number
  page: number
  pageSize: number
}

/** 创建表参数 */
export interface CreateTableParams {
  tableName: string
  tableComment?: string
  columns: ColumnItem[]
}

/** 代码预览文件 */
export interface PreviewFile {
  path: string
  content: string
}

/** 代码预览响应 */
export interface PreviewResponse {
  files?: PreviewFile[]
}

/** 构建响应 */
export interface BuildResponse {
  success?: boolean
  message?: string
}

/** DDL 执行响应 */
export interface ExecuteDDLResponse {
  success?: boolean
  message?: string
}

/** 菜单树节点 */
export interface MenuTreeItem {
  id: number
  title: string
  path: string
  children?: MenuTreeItem[]
}

/** 动态选项（合并静态和后端数据） */
export interface GenCodeSelects {
  addonList?: Array<{ value: string; label: string }>
  designTypes?: Array<{ value: string; label: string }>
  queryType?: Array<{ value: string; label: string }>
  genPaths?: Record<string, string>
}

// ==================== 静态配置数据 ====================
// 这些数据不需要从后端获取，前端静态维护

export const STATIC_SELECTS = {
  addonList: [
    { value: 'cms', label: 'CMS 内容插件' },
    { value: 'shop', label: 'Shop 商城插件' }
  ],
  designTypes: [
    { value: 'pk', label: '主键' },
    { value: 'string', label: '字符串' },
    { value: 'number', label: '数字' },
    { value: 'float', label: '浮点数' },
    { value: 'switch', label: '开关' },
    { value: 'radio', label: '单选框' },
    { value: 'checkbox', label: '复选框' },
    { value: 'select', label: '下拉选择' },
    { value: 'selects', label: '下拉多选' },
    { value: 'textarea', label: '文本域' },
    { value: 'password', label: '密码' },
    { value: 'datetime', label: '日期时间' },
    { value: 'date', label: '日期' },
    { value: 'time', label: '时间' },
    { value: 'timestamp', label: '时间戳' },
    { value: 'image', label: '图片上传' },
    { value: 'images', label: '多图上传' },
    { value: 'file', label: '文件上传' },
    { value: 'files', label: '多文件上传' },
    { value: 'editor', label: '富文本' },
    { value: 'color', label: '颜色选择' },
    { value: 'icon', label: '图标选择' },
    { value: 'city', label: '城市选择' },
    { value: 'remoteSelect', label: '远程下拉' },
    { value: 'remoteSelects', label: '远程多选' },
    { value: 'weigh', label: '权重(拖拽排序)' }
  ],
  queryType: [
    { value: 'eq', label: '精确匹配(=)' },
    { value: 'neq', label: '不等于(!=)' },
    { value: 'like', label: '模糊匹配(LIKE)' },
    { value: 'gt', label: '大于(>)' },
    { value: 'gte', label: '大于等于(>=)' },
    { value: 'lt', label: '小于(<)' },
    { value: 'lte', label: '小于等于(<=)' },
    { value: 'between', label: '区间(BETWEEN)' },
    { value: 'in', label: '包含(IN)' }
  ],
  genPaths: {
    apiPath: 'api/admin',
    controllerPath: 'internal/controller/admin',
    logicPath: 'internal/logic',
    inputPath: 'internal/model/input/adminin',
    webApiPath: '../newweb/src/api/backend',
    webViewsPath: '../newweb/src/views/backend'
  }
}

export const STATIC_MENU_TREE = [
  {
    id: 1,
    title: '系统管理',
    path: '/system',
    children: [
      { id: 11, title: '用户管理', path: '/system/user' },
      { id: 12, title: '角色管理', path: '/system/role' },
      { id: 13, title: '菜单管理', path: '/system/menu' }
    ]
  },
  {
    id: 2,
    title: '内容管理',
    path: '/content',
    children: [
      { id: 21, title: '文章管理', path: '/content/article' },
      { id: 22, title: '分类管理', path: '/content/category' }
    ]
  }
]

// ==================== API 函数 ====================

/** 获取下拉选项 */
export async function fetchGenCodesSelects(): Promise<GenCodeSelects> {
  try {
    const data = await api.get<GenCodeSelects>('/selects')
    return { ...STATIC_SELECTS, ...(data || {}) }
  } catch (error) {
    console.error('[genCodes->data] request failed:', error)
    return STATIC_SELECTS
  }
}

/** 获取数据库表列表 */
export async function fetchGenCodesTableSelect(
  keyword?: string
): Promise<{ list: TableSelectItem[] }> {
  const params = keyword ? { keyword } : undefined
  const data = await api.get<TableSelectItem[]>('/table-select', params as Record<string, unknown>)
  return { list: data || [] }
}

/** 获取字段列表 */
export async function fetchGenCodesColumnList(tableName: string): Promise<{ list: ColumnItem[] }> {
  const data = await api.get<ColumnItem[]>('/column-list', { tableName })
  return { list: data || [] }
}

/** 获取生成配置列表 */
export async function fetchGenCodesList(params: {
  keyword?: string
  page?: number
  pageSize?: number
}): Promise<GenCodeListResponse> {
  // 后端返回 {data: [...], total, page, pageSize, success}
  // api-base 会提取 data 字段，但我们需要完整的分页信息
  // 因此使用 req 直接获取原始响应
  const data = await api.req<{
    data: GenCodeConfig[]
    total: number
    page: number
    pageSize: number
  }>('/list', {
    method: 'GET',
    headers: { 'Content-Type': 'application/json' }
  })
  return {
    list: data?.data || [],
    total: data?.total || 0,
    page: data?.page || 1,
    pageSize: data?.pageSize || 20
  }
}

/** 删除配置 */
export async function fetchGenCodesDelete(params: {
  id: string
  deleteFiles?: boolean
  deleteMenus?: boolean
}): Promise<{ success: boolean }> {
  await api.post<void>('/delete', params)
  return { success: true }
}

/** 获取配置详情 */
export async function fetchGenCodesView(id: string): Promise<GenCodeConfig | null> {
  const data = await api.get<GenCodeConfig>('/view', { id })
  return data || null
}

/** 保存配置 */
export async function fetchGenCodesEdit(params: GenCodeConfig): Promise<{ success: boolean }> {
  await api.post<void>('/edit', params)
  return { success: true }
}

/** 创建数据表 */
export async function fetchGenCodesCreateTable(
  params: CreateTableParams
): Promise<{ tableName: string }> {
  const data = await api.post<{ tableName: string }>('/create-table', params)
  return { tableName: data?.tableName || params.tableName }
}

/** 预览代码 */
export async function fetchGenCodesPreview(
  params: GenCodeConfig
): Promise<{ files: PreviewFile[] }> {
  const data = await api.post<PreviewResponse>('/preview', params)
  return { files: data?.files || [] }
}

/** 执行代码生成 */
export async function fetchGenCodesBuild(params: GenCodeConfig): Promise<BuildResponse> {
  const data = await api.post<BuildResponse>('/build', params)
  return { success: true, message: data?.message }
}

/** 同步字段 */
export async function fetchGenCodesSyncFields(params: {
  tableName: string
}): Promise<{ list: ColumnItem[] }> {
  const data = await api.post<ColumnItem[]>('/sync-fields', params)
  return { list: data || [] }
}

/** 执行 DDL */
export async function fetchGenCodesExecuteDDL(params: {
  ddl: string
}): Promise<ExecuteDDLResponse> {
  const data = await api.post<ExecuteDDLResponse>('/execute-ddl', params)
  return { success: true, message: data?.message }
}

/** 获取菜单树 */
export async function fetchGetMenuTree(): Promise<MenuTreeItem[]> {
  return STATIC_MENU_TREE
}

/** 发布前端文件 */
export async function fetchGenCodesPublishFrontend(): Promise<{ success: boolean }> {
  return { success: true }
}

/** 字段类型映射 */
export function mapDbTypeToDesignType(
  dbType: string,
  columnName: string
): {
  designType: string
  formType: string
} {
  const lowerType = dbType.toLowerCase()

  if (columnName === 'id' || lowerType.includes('primary')) {
    return { designType: 'pk', formType: 'input' }
  }

  if (lowerType.includes('timestamp') || lowerType.includes('datetime')) {
    return { designType: 'timestamp', formType: 'datetime' }
  }
  if (lowerType.includes('date')) {
    return { designType: 'date', formType: 'date' }
  }
  if (lowerType.includes('time')) {
    return { designType: 'time', formType: 'time' }
  }

  if (lowerType.includes('int') || lowerType.includes('bigint') || lowerType.includes('smallint')) {
    if (columnName === 'status' || lowerType.includes('tinyint(1)')) {
      return { designType: 'switch', formType: 'switch' }
    }
    return { designType: 'number', formType: 'inputNumber' }
  }
  if (
    lowerType.includes('decimal') ||
    lowerType.includes('float') ||
    lowerType.includes('double')
  ) {
    return { designType: 'float', formType: 'inputNumber' }
  }

  if (lowerType.includes('text') || lowerType.includes('longtext')) {
    if (columnName === 'content' || columnName === 'description' || columnName === 'body') {
      return { designType: 'editor', formType: 'richEditor' }
    }
    return { designType: 'textarea', formType: 'textarea' }
  }

  if (lowerType.includes('varchar') || lowerType.includes('char')) {
    if (
      columnName.includes('image') ||
      columnName.includes('avatar') ||
      columnName.includes('cover')
    ) {
      return { designType: 'image', formType: 'imageUpload' }
    }
    if (columnName.includes('icon')) {
      return { designType: 'icon', formType: 'input' }
    }
    if (columnName.includes('color') || columnName.includes('colour')) {
      return { designType: 'color', formType: 'input' }
    }
    if (columnName === 'password' || columnName === 'pwd') {
      return { designType: 'password', formType: 'input' }
    }
    return { designType: 'string', formType: 'input' }
  }

  return { designType: 'string', formType: 'input' }
}

/** 转换字段配置 */
export function transformColumnForFrontend(column: ColumnItem): ColumnConfig {
  const mapped = mapDbTypeToDesignType(column.db_type || column.dbType || '', column.name)

  return {
    ...column,
    id: column.id || column.ordinal_position || 1,
    name: column.name,
    comment: column.comment || column.column_comment || '',
    dbType: column.db_type || column.dbType || '',
    goType: column.go_type || column.goType || 'string',
    tsType: column.ts_type || column.tsType || 'string',
    designType: column.design_type || column.designType || mapped.designType,
    formType: column.form_type || column.formType || mapped.formType,
    isPk: column.is_pk ?? column.isPk ?? 0,
    isList: column.is_list !== undefined ? column.is_list : 1,
    isEdit: column.is_edit !== undefined ? column.is_edit : 1,
    isQuery: column.is_query !== undefined ? column.is_query : 0,
    isRequired: column.is_required !== undefined ? column.is_required : 0,
    _tableProps: column._tableProps || {
      render: column.designType === 'image' ? 'image' : 'none',
      operator: column.designType === 'string' ? 'like' : 'eq',
      sortable: 'false'
    },
    _formProps: column._formProps || null
  }
}
