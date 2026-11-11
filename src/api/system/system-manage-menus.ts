/**
 * system-manage 菜单/权限/同步 API
 */
import { ElMessage } from '@/utils/element'
import { logger } from '@/utils/logger'
import { useSupabase } from '@/composables'
import { getUser as getAuthUser } from '@/services/auth/auth-service'
import { routeModules } from '@/router/modules'
import {
  getUnifiedButtonPermissionRoleMap,
  getAllUnifiedButtonPermissionKeys,
  R_USER_DENY_PATTERNS
} from '@/config/modules/button-permissions'
import type { AppRouteRecord } from '@/types/router'
import type {
  MenuItem,
  FrontendButtonPermissionRow,
  FrontendMenuPermissionSyncResult,
  SupabaseResult
} from './system-manage.types'

const { supabase, keysToSnakeDeep, responseHandle } = useSupabase()

// 获取有用的菜单列表
export async function fetchGetEnableMenuList() {
  const query = supabase
    .from('sys_menu')
    .select('*', { count: 'exact' })
    .order('sort', { ascending: true })

  return await responseHandle<MenuItem[]>(
    () =>
      query as unknown as Promise<{
        data: MenuItem[] | null
        error: { message: string } | null
        count: number | null
      }>,
    { ignoreCheck: true }
  )
}

// 保存角色权限
export async function saveRoleMenuList(params: { p_role_id: string; p_menu_ids: string[] }) {
  return await responseHandle(
    () =>
      supabase.rpc('set_role_menus', params) as unknown as Promise<{
        data: null
        error: { message: string } | null
        count: number | null
      }>,
    {
      showMessage: true
    }
  )
}

// 获取菜单列表
export async function fetchGetMenuList(params: AppRouteRecord) {
  const { name, path } = params

  let query = supabase
    .from('sys_menu')
    .select('*', { count: 'exact' })
    .order('sort', { ascending: true })

  if (name && name.trim()) {
    query = query.filter('meta->>title', 'ilike', `%${name}%`)
  }

  if (path && path.trim()) {
    query = query.ilike('path', `%${path}%`)
  }

  return await responseHandle<MenuItem[]>(
    () =>
      query as unknown as Promise<{
        data: MenuItem[] | null
        error: { message: string } | null
        count: number | null
      }>,
    { ignoreCheck: true }
  )
}

/**
 * 规范化路由 component 路径（写入 sys_menu.component）。
 *
 * R6 修复要点：
 *  1) 路由表统一使用字符串 component（如 '/quant-analysis/performance/index'），
 *     这是唯一能稳定同步到 DB 的写法。
 *  2) 函数式 component（`() => import('@/views/...')`）在 **生产构建后会被 Vite 编译成
 *     `() => __vitePreload(() => import("./index-XXXX.js"), __vite__mapDeps([...]))`**，
 *     源码路径 `@/views/...` 已被替换为 hash 化的 chunk 文件名，正则匹配必然落空 →
 *     `component` 写成空串 → 该菜单在 rbac 模式下被 `MenuProcessor` 过滤掉（幽灵菜单）。
 *     因此函数式分支提取失败时**不再静默返回空串**，而是保留原值并告警。
 */
function normalizeRouteComponent(component: AppRouteRecord['component']): string {
  if (!component) return ''
  // 函数式组件（懒加载）：() => import('@/views/...') → 提取 @/ 后的路径，格式与字符串 component 对齐
  if (typeof component !== 'string') {
    const m = String(component).match(/['"]@\/([^'"]+)['"]/)
    if (m) {
      let p = m[1]
        .replace(/\/index\.vue$/, '')
        .replace(/\.vue$/, '')
        .replace(/^views\//, '') // 剥离 views/ 前缀，与字符串 component 格式对齐
      if (p !== '/index/index') p = p.replace(/\/index$/, '')
      return p.startsWith('/') ? p : `/${p}`
    }
    // 生产构建下函数式 component 的源码路径已被 chunk 名替换，无法还原。
    // 写空串会让该菜单在 rbac 模式被过滤（幽灵菜单），因此显式告警并跳过本次同步。
    logger.warn(
      '[system-manage-menus] 路由使用了函数式 component，无法提取可同步的组件路径；' +
        '请改用字符串 component（如 "/quant-analysis/performance/index"）。该条将被跳过，避免写入空串。'
    )
    return ''
  }
  if (component === '/index/index' || component === 'Layout') return '/index/index'

  let normalized = component.replace(/\/index\.vue$/, '')
  normalized = normalized.replace(/\.vue$/, '')
  if (normalized !== '/index/index') {
    normalized = normalized.replace(/\/index$/, '')
  }
  if (normalized && !normalized.startsWith('/')) {
    normalized = `/${normalized}`
  }
  return normalized
}

function buildFullRoutePath(path: string, parentPath: string | null): string {
  const currentPath = path || ''
  if (currentPath.startsWith('http://') || currentPath.startsWith('https://')) {
    return currentPath
  }
  if (!parentPath) {
    return currentPath || '/'
  }
  return `${parentPath.replace(/\/$/, '')}/${currentPath.replace(/^\//, '')}`.replace(/\/+/g, '/')
}

function buildFrontendMenuList(
  routes: AppRouteRecord[],
  parentPath: string | null = null,
  startSort = 0
): Array<Record<string, unknown>> {
  const list: Array<Record<string, unknown>> = []

  routes.forEach((route, index) => {
    const fullPath = buildFullRoutePath(route.path || '', parentPath)
    const id = fullPath || `route-${parentPath}-${index}`
    const hasChildren = Boolean(route.children?.length)

    let type = 'menu'
    if (hasChildren) type = 'folder'
    else if (route.meta?.isAuthButton) type = 'button'

    // R6：函数式 component 在生产构建下无法提取组件路径 → 会写空串 → rbac 模式成幽灵菜单
    //（MenuProcessor 会把 component 为空的叶子菜单整条过滤掉，菜单在 UI 上静默消失）。
    // 叶子菜单：整条跳过，不写空串（replace 模式下它会被 delete 清理，比留残缺行更干净）。
    // 文件夹菜单：component 对渲染无影响（MenuProcessor 对 type=folder 直接放行），保留以维持父子结构。
    const normalizedComponent = normalizeRouteComponent(route.component)
    const unresolvableFunctionComponent =
      !normalizedComponent && Boolean(route.component) && typeof route.component !== 'string'
    if (unresolvableFunctionComponent && !hasChildren) {
      return
    }

    list.push({
      id,
      parentId: parentPath,
      path: fullPath,
      name: route.name || '',
      component: normalizedComponent,
      type,
      sort: startSort + index,
      meta: {
        title: route.meta?.title || '',
        icon: route.meta?.icon || '',
        isHide: route.meta?.isHide || false,
        isEnable: route.meta?.isEnable !== false,
        keepAlive: route.meta?.keepAlive || false,
        isIframe: route.meta?.isIframe || false,
        link: route.meta?.link || '',
        roles: route.meta?.roles || [],
        fixedTab: route.meta?.fixedTab || false,
        isAuthButton: route.meta?.isAuthButton || false,
        authMark: route.meta?.authMark || '',
        group: route.meta?.group || ''
      }
    })

    if (hasChildren) {
      list.push(...buildFrontendMenuList(route.children || [], fullPath, 0))
    }
  })

  return list
}

function collectRoleMenuAndButtonPermissions(routes: AppRouteRecord[]) {
  const roleMenuMap = new Map<string, Set<string>>()
  const buttonPermissionMap = getUnifiedButtonPermissionRoleMap()

  const visit = (routeList: AppRouteRecord[], parentPath: string | null = null) => {
    routeList.forEach((route, index) => {
      const fullPath = buildFullRoutePath(route.path || '', parentPath)
      const menuId = fullPath || `route-${parentPath}-${index}`
      const roles = route.meta?.roles || []

      roles.forEach((roleCode) => {
        if (!roleMenuMap.has(roleCode)) roleMenuMap.set(roleCode, new Set())
        roleMenuMap.get(roleCode)?.add(menuId)
      })

      if (route.children?.length) {
        visit(route.children, fullPath)
      }
    })
  }

  visit(routes)

  return { roleMenuMap, buttonPermissionMap }
}

/**
 * 将菜单列表同步到 Supabase sys_menu 表
 */
export async function syncMenusFromRoutes(
  payload: Array<Record<string, unknown>>,
  options?: { replace?: boolean; showMessage?: boolean }
) {
  if (!payload?.length)
    return await responseHandle(
      () =>
        Promise.resolve({
          data: [] as MenuItem[],
          error: null,
          count: null
        }) as unknown as Promise<{
          data: MenuItem[] | null
          error: { message: string } | null
          count: number | null
        }>,
      { showMessage: true }
    )
  const sorted = [...payload].sort((a, b) =>
    String(a.path ?? '').localeCompare(String(b.path ?? ''))
  )
  const rows = sorted.map(
    (row) =>
      keysToSnakeDeep({
        id: row.id,
        parentId: row.parentId ?? row.parent_id ?? null,
        path: row.path,
        name: row.name,
        component: row.component ?? '',
        type: row.type ?? 'menu',
        sort: row.sort ?? 0,
        meta: row.meta ?? {}
      }) as Record<string, unknown>
  )
  const payloadIds = rows
    .map((r) => r.id)
    .filter((id): id is string => typeof id === 'string' && id.length > 0)

  if (options?.replace && payloadIds.length > 0) {
    const { data: existing } = await supabase.from('sys_menu').select('id')
    const existingIds = (existing ?? []).map((r: { id: string }) => r.id)
    const toDelete = existingIds.filter((id: string) => !payloadIds.includes(id))
    if (toDelete.length > 0) {
      await responseHandle(
        () =>
          supabase.from('sys_menu').delete().in('id', toDelete) as unknown as Promise<{
            data: null
            error: { message: string } | null
            count: number | null
          }>,
        {
          showMessage: false
        }
      )
    }
  }

  return await responseHandle(
    () =>
      supabase
        .from('sys_menu')
        .upsert(rows as never, { onConflict: 'id' }) as unknown as SupabaseResult,
    { showMessage: options?.showMessage ?? true, message: `已同步 ${rows.length} 条菜单` }
  )
}

export async function syncFrontendRoutePermissions(options?: {
  replace?: boolean
  syncRolePermissions?: boolean
  syncButtonPermissions?: boolean
}) {
  const frontendMenus = buildFrontendMenuList(routeModules)

  if (!frontendMenus.length) {
    return { data: null, error: new Error('未找到可同步的前端路由') }
  }

  const shouldSyncRolePermissions = options?.syncRolePermissions ?? false
  const shouldSyncButtonPermissions = options?.syncButtonPermissions ?? false

  const menuSyncResult = await syncMenusFromRoutes(frontendMenus, {
    replace: options?.replace ?? true,
    showMessage: false
  })
  if (menuSyncResult.error) {
    return menuSyncResult
  }

  if (!shouldSyncRolePermissions && !shouldSyncButtonPermissions) {
    const result: FrontendMenuPermissionSyncResult = {
      menuCount: frontendMenus.length,
      menuPermissionCount: 0,
      buttonPermissionCount: 0
    }

    ElMessage.success(`同步成功：${result.menuCount} 条菜单（未覆盖角色菜单/按钮权限）`)

    return { data: result, error: null }
  }

  const { roleMenuMap, buttonPermissionMap } = collectRoleMenuAndButtonPermissions(routeModules)
  const roleCodes = Array.from(
    new Set([
      ...(shouldSyncRolePermissions ? Array.from(roleMenuMap.keys()) : []),
      ...(shouldSyncButtonPermissions ? Array.from(buttonPermissionMap.keys()) : [])
    ])
  )
  const _allKnownButtonKeys = getAllUnifiedButtonPermissionKeys()

  const { data: roleRows, error: roleError } = await supabase
    .from('roles')
    .select('id, role_code')
    .in('role_code', roleCodes)

  if (roleError) {
    return { data: null, error: roleError }
  }

  const roleCodeToId = new Map(
    (roleRows || []).map((row: { id: string; role_code: string }) => [row.role_code, row.id])
  )

  const menuPermissionRows = shouldSyncRolePermissions
    ? Array.from(roleMenuMap.entries()).flatMap(([roleCode, menuIds]) => {
        const roleId = roleCodeToId.get(roleCode)
        if (!roleId) return []
        return Array.from(menuIds).map((menuId) => ({ role_id: roleId, menu_id: menuId }))
      })
    : []

  const buttonPermissionRows: FrontendButtonPermissionRow[] = shouldSyncButtonPermissions
    ? Array.from(buttonPermissionMap.entries()).flatMap(([roleCode, buttonKeys]) => {
        const roleId = roleCodeToId.get(roleCode)
        if (!roleId) return []
        let filteredKeys = Array.from(buttonKeys)
        // R_USER 角色过滤掉导出/导入/上传类按钮权限
        if (roleCode === 'R_USER') {
          filteredKeys = filteredKeys.filter(
            (key) => !R_USER_DENY_PATTERNS.some((pattern) => pattern.test(key))
          )
        }
        return filteredKeys.map((buttonKey) => ({
          role_id: roleId,
          button_key: buttonKey
        }))
      })
    : []

  if (shouldSyncRolePermissions) {
    await supabase.from('sys_role_menu').delete().in('role_id', Array.from(roleCodeToId.values()))
    if (menuPermissionRows.length > 0) {
      const { error } = await supabase.from('sys_role_menu').upsert(menuPermissionRows, {
        onConflict: 'role_id,menu_id'
      })
      if (error) {
        return { data: null, error }
      }
    }
  }

  if (shouldSyncButtonPermissions) {
    await supabase
      .from('sys_role_button_permissions')
      .delete()
      .in('role_id', Array.from(roleCodeToId.values()))
    if (buttonPermissionRows.length > 0) {
      const { error } = await supabase
        .from('sys_role_button_permissions')
        .upsert(buttonPermissionRows, { onConflict: 'role_id,button_key' })
      if (error) {
        return { data: null, error }
      }
    }
  }

  const result: FrontendMenuPermissionSyncResult = {
    menuCount: frontendMenus.length,
    menuPermissionCount: menuPermissionRows.length,
    buttonPermissionCount: buttonPermissionRows.length
  }

  ElMessage.success(
    `同步成功：${result.menuCount} 条菜单、${result.menuPermissionCount} 条菜单权限、${result.buttonPermissionCount} 条按钮权限`
  )

  return { data: result, error: null }
}

/*删除菜单*/
export async function deleteMenu(params: { ids: string[] }) {
  const { ids } = params
  const validIds = Array.isArray(ids)
    ? ids.filter((id) => id != null && String(id).trim() !== '')
    : []
  if (validIds.length === 0) {
    const msg = '未找到要删除的菜单 ID'
    ElMessage.error(msg)
    throw new Error(msg)
  }
  return await responseHandle(
    () =>
      supabase.from('sys_menu').delete().in('id', validIds) as unknown as Promise<{
        data: null
        error: { message: string } | null
        count: number | null
      }>,
    {
      showMessage: true,
      message: '菜单删除成功'
    }
  )
}

/*新增菜单*/
export async function addMenu(params: AppRouteRecord) {
  return await responseHandle(
    () =>
      supabase
        .from('sys_menu')
        .insert(
          keysToSnakeDeep<Record<string, unknown>>(params) as never
        ) as unknown as SupabaseResult,
    {
      showMessage: true
    }
  )
}

/**
 * 将指定菜单加入当前登录用户所属角色的权限（写入 sys_role_menu），使新菜单立即在侧栏显示
 */
export async function addMenuToCurrentUserRole(menuId: string): Promise<void> {
  if (!menuId) return
  const {
    data: { user }
  } = await getAuthUser()
  if (!user?.id) return
  const { data: appUser } = await supabase
    .from('app_users')
    .select('role_id')
    .eq('auth_user_id', user.id)
    .maybeSingle()
  const roleId = appUser?.role_id
  if (!roleId) return
  await responseHandle(
    () =>
      supabase
        .from('sys_role_menu')
        .upsert({ role_id: roleId, menu_id: menuId }, { onConflict: 'role_id,menu_id' }),
    { showMessage: false }
  )
}

/*编辑菜单*/
export async function editMenu(params: AppRouteRecord) {
  const { id } = params
  return await responseHandle(
    () =>
      supabase
        .from('sys_menu')
        .update(keysToSnakeDeep<Record<string, unknown>>(params) as never)
        .eq('id', id!) as unknown as SupabaseResult,
    {
      showMessage: true
    }
  )
}

/*获取当前用户的菜单权限*/
export async function fetchCurrentUserMenu() {
  const result = await responseHandle<{ flat: MenuItem[]; tree: MenuItem[] }>(
    () =>
      supabase.rpc('get_menus_for_current_user') as unknown as Promise<{
        data: { flat: MenuItem[]; tree: MenuItem[] } | null
        error: { message: string } | null
        count: number | null
      }>,
    {
      showMessage: false,
      ignoreCheck: true
    }
  )

  // RPC 返回 { flat: [...], tree: [...] }，需要取 flat 数组
  if (result.data && !Array.isArray(result.data)) {
    const obj = result.data as unknown as { flat?: MenuItem[]; tree?: MenuItem[] }
    return { data: (obj.flat as MenuItem[]) || [], error: null, total: 0 }
  }

  return {
    data: (result.data as unknown as MenuItem[]) || [],
    error: result.error,
    total: result.total
  }
}

/*获取角色的按钮权限*/
export async function getRoleButtonPermissions(params: { roleId?: string }) {
  const { roleId } = params
  if (!roleId) {
    return { data: [] as string[], error: null }
  }

  try {
    const result = await responseHandle<{ button_key: string }[]>(
      () =>
        supabase
          .from('sys_role_button_permissions')
          .select('button_key')
          .eq('role_id', roleId) as unknown as Promise<{
          data: { button_key: string }[] | null
          error: { message: string } | null
          count: number | null
        }>,
      {
        showMessage: false,
        ignoreCheck: true
      }
    )
    const buttonKeys = (result.data || []).map(
      (item: { button_key?: string; buttonKey?: string }) => item.button_key || item.buttonKey
    )
    return { data: buttonKeys, error: result.error }
  } catch (error) {
    logger.error('getRoleButtonPermissions error:', error)
    return { data: [] as string[], error }
  }
}

/*保存角色的按钮权限*/
export async function saveRoleButtonPermissions(params: {
  roleId?: string
  buttonPermissions: string[]
}) {
  const { roleId, buttonPermissions } = params

  if (!roleId) {
    ElMessage.error('角色 ID 不能为空')
    return { data: null, error: { message: '角色 ID 不能为空' } }
  }

  try {
    await supabase.from('sys_role_button_permissions').delete().eq('role_id', roleId)

    if (buttonPermissions.length > 0) {
      const insertData = buttonPermissions.map((buttonKey) => ({
        role_id: roleId,
        button_key: buttonKey
      }))

      const { error } = await supabase.from('sys_role_button_permissions').insert(insertData)

      if (error) {
        throw error
      }
    }

    return { data: true, error: null }
  } catch (error: unknown) {
    logger.error('保存按钮权限失败:', error)
    return { data: null, error }
  }
}

/*获取当前用户的按钮权限*/
export async function getCurrentUserButtonPermissions() {
  try {
    const result = await responseHandle(
      () => supabase.rpc('get_button_permissions_for_current_user'),
      {
        showMessage: false,
        ignoreCheck: true
      }
    )
    const buttonKeys = (result.data || []).map((item: unknown) => {
      if (typeof item === 'string') return item
      if (item && typeof item === 'object') {
        const record = item as { button_key?: string; buttonKey?: string }
        return record.button_key || record.buttonKey || ''
      }
      return ''
    })
    return { data: buttonKeys, error: result.error }
  } catch (error) {
    logger.error('getCurrentUserButtonPermissions error:', error)
    return { data: [], error }
  }
}
