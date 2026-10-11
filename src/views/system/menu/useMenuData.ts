// 审计#9批次2: 类型错误已修复
import { nextTick, ref, reactive, computed, h } from 'vue'
import DictTag from '@/components/common/DictTag.vue'
import { formatMenuTitle } from '@/utils/router'
import { useTableColumns, useAppMode } from '@/composables'
import type { AppRouteRecord } from '@/types/router'
import TreeUtils from '@/utils/tree'
import { ElMessage, ElMessageBox } from 'element-plus'
import { DictType } from '@/enums/dictEnum'
import { formatWithDayjs } from '@/utils/time'
import {
  deleteMenu,
  fetchGetMenuList,
  fetchCurrentUserMenu,
  syncFrontendRoutePermissions
} from '@/api/system/system-manage'
import { routeModules } from '@/router/modules'
import { useMenuStore } from '@/store/modules/menu'
import { compareFrontendAndBackend } from '@/utils/sync-routes'

/**
 * 将前端路由配置转为菜单列表（与后台 menus 表结构兼容：id、parentId、path、meta、type、sort）
 * 与 syncRoutes.ts 中的 routesToMenuList 保持一致
 */
function buildMenuListFromRoutes(
  routes: AppRouteRecord[] = routeModules,
  parentPath: string | null = null,
  startSort = 0
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
): Array<Record<string, any>> {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const list: Array<Record<string, any>> = []
  if (!Array.isArray(routes)) return list

  routes.forEach((r, i) => {
    const pathSegment = r.path || ''
    const fullPath = parentPath
      ? `${parentPath.replace(/\/$/, '')}/${pathSegment.replace(/^\//, '')}`.replace(/\/+/g, '/')
      : pathSegment || '/'

    const id = fullPath || `route-${parentPath}-${i}`

    const hasChildren = !!(r.children && r.children.length > 0)

    let type = 'menu'
    if (hasChildren) {
      type = 'folder'
    } else if (r.meta?.isAuthButton) {
      type = 'button'
    }

    list.push({
      id,
      parentId: parentPath,
      path: fullPath,
      name: r.name || '',
      component: r.component ?? '',
      type,
      sort: startSort + i,
      meta: r.meta ?? {}
    })

    if (hasChildren && r.children) {
      list.push(...buildMenuListFromRoutes(r.children, fullPath, 0))
    }
  })
  return list
}

export function useMenuData() {
  const treeUtils = new TreeUtils({
    idKey: 'id',
    parentKey: 'parentId',
    childrenKey: 'children',
    deepClone: true
  })

  // 状态管理
  const loading = ref(false)
  const isExpanded = ref(false)
  const syncing = ref(false)
  const loadingDatabase = ref(false)
  const isFromFrontendRoutes = ref(true)

  // 差异检查相关
  const diffDialogVisible = ref(false)
  const diffData = ref<{
    frontendCount: number
    backendCount: number
    diffCount: number
    frontendOnly: AppRouteRecord[]
    backendOnly: AppRouteRecord[]
  } | null>(null)

  // 弹窗相关
  const dialogVisible = ref(false)
  const editData = ref<AppRouteRecord | undefined>()
  const lockMenuType = ref(false)

  // 搜索相关
  const initialSearchState = {
    name: '',
    path: '',
    menuType: '',
    status: ''
  }

  const formFilters = reactive({ ...initialSearchState })
  const appliedFilters = reactive({ ...initialSearchState })

  const formItems = computed(() => [
    {
      label: '菜单名称',
      key: 'name',
      type: 'input',
      props: { clearable: true, placeholder: '菜单名称/权限标识' }
    },
    {
      label: '路由地址',
      key: 'path',
      type: 'input',
      props: { clearable: true, placeholder: '如 /system/user' }
    },
    {
      label: '菜单类型',
      key: 'menuType',
      type: 'select',
      props: {
        clearable: true,
        placeholder: '全部',
        options: [
          { label: '全部', value: '' },
          { label: '目录', value: 'folder' },
          { label: '菜单', value: 'menu' },
          { label: '按钮', value: 'button' }
        ]
      }
    },
    {
      label: '状态',
      key: 'status',
      type: 'select',
      props: {
        clearable: true,
        placeholder: '全部',
        options: [
          { label: '全部', value: '' },
          { label: '启用', value: '1' },
          { label: '禁用', value: '0' }
        ]
      }
    }
  ])

  // 表格列配置
  const { columnChecks, columns } = useTableColumns(() => [
    {
      prop: 'meta.title',
      label: '菜单名称',
      minWidth: 160,
      formatter: (row: AppRouteRecord) => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const title = formatMenuTitle(row.meta?.title ?? (row as any).title)
        return h('span', title || '-')
      }
    },
    {
      prop: 'type',
      label: '菜单类型',
      width: 100,
      formatter: (row: AppRouteRecord) => {
        return h(DictTag, {
          dictType: DictType.MENU_TYPE,
          value: row.type || 'menu',
          size: 'small'
        })
      }
    },
    {
      prop: 'path',
      label: '路由地址',
      minWidth: 140,
      formatter: (row: AppRouteRecord) => {
        if (row.meta?.isAuthButton) return '-'
        return row.meta?.link || row.path || '-'
      }
    },
    {
      prop: 'component',
      label: '组件路径',
      minWidth: 140,
      formatter: (row: AppRouteRecord) => row.component || '-'
    },
    {
      prop: 'name',
      label: '权限标识',
      minWidth: 120,
      formatter: (row: AppRouteRecord) => {
        if (row.children?.length) {
          if (row.children.some((item: AppRouteRecord) => item.meta?.menuType === 'button')) {
            return `${row.children.length} 个权限标识`
          } else {
            return row.name || '-'
          }
        } else {
          return row.name || '-'
        }
      }
    },
    {
      prop: 'sort',
      label: '排序',
      width: 80,
      align: 'center'
    },
    {
      prop: 'status',
      label: '状态',
      width: 90,
      formatter: (row: AppRouteRecord) => {
        const enabled = row.meta?.isEnable !== false
        return h(DictTag, {
          dictType: DictType.MENU_STATUS,
          value: enabled ? '1' : '0',
          size: 'small'
        })
      }
    },
    {
      prop: 'updateTime',
      label: '更新时间',
      width: 170,
      formatter: (row: AppRouteRecord) =>
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        formatWithDayjs((row as any)?.updateTime ?? (row as any)?.updatedAt) || '-'
    },
    {
      prop: 'operation',
      label: '操作',
      width: 180,
      useSlot: true,
      slotName: 'operation'
    }
  ])

  // 数据相关
  const tableData = ref<AppRouteRecord[]>([])

  /**
   * 加载前端路由配置
   */
  const loadFrontendRoutes = (): void => {
    try {
      loading.value = true
      isFromFrontendRoutes.value = true

      let list = buildMenuListFromRoutes()

      const { name, path } = formFilters
      if (name) {
        const key = name.toLowerCase()
        list = list.filter(
          (item) =>
            (item.meta?.title && String(item.meta.title).toLowerCase().includes(key)) ||
            (item.path && item.path.toLowerCase().includes(key))
        )
      }
      if (path) {
        const key = path.toLowerCase()
        list = list.filter((item) => item.path && item.path.toLowerCase().includes(key))
      }

      tableData.value = treeUtils.listToTree(
        list,
        (a, b) => (a.sort ?? 0) - (b.sort ?? 0)
      ) as AppRouteRecord[]
    } finally {
      loading.value = false
    }
  }

  /** 后端模式下刷新左侧菜单栏 */
  const refreshSidebarMenu = async (): Promise<void> => {
    const { isBackendMode } = useAppMode()
    if (!isBackendMode.value) return
    try {
      const result = await fetchCurrentUserMenu()
      const menus = Array.isArray(result.data) ? result.data : []
      if (menus.length === 0) return
      const menuStore = useMenuStore()
      menuStore.setMenuList(treeUtils.sortTreeByField(menus, 'sort') as AppRouteRecord[])
      await nextTick()
    } catch (error: unknown) {
      console.error('[index->menuStore] error:', error)
    }
  }

  /**
   * 查看数据库菜单：从数据库加载菜单并显示
   */
  const handleLoadFromDatabase = async (): Promise<void> => {
    try {
      loading.value = true
      loadingDatabase.value = true

      const res = await fetchGetMenuList({} as AppRouteRecord)
      const data = res?.data

      if (!data || (Array.isArray(data) && data.length === 0)) {
        ElMessage.warning('数据库中没有菜单数据，请先执行"检查并同步"')
        isFromFrontendRoutes.value = true
        loadFrontendRoutes()
        return
      }

      let list: AppRouteRecord[] = Array.isArray(data) ? (data as unknown as AppRouteRecord[]) : []

      const { name, path } = formFilters
      if (name) {
        const key = name.toLowerCase()
        list = list.filter(
          (item) =>
            String(item.meta.title).toLowerCase().includes(key) ||
            (item.path && item.path.toLowerCase().includes(key))
        )
      }
      if (path) {
        const key = path.toLowerCase()
        list = list.filter((item) => item.path && item.path.toLowerCase().includes(key))
      }

      tableData.value = treeUtils.listToTree(
        list,
        (a, b) => (a.sort ?? 0) - (b.sort ?? 0)
      ) as AppRouteRecord[]
      isFromFrontendRoutes.value = false

      await refreshSidebarMenu()

      ElMessage.success(`已加载数据库菜单，共 ${list.length} 条`)
    } catch (error) {
      console.error('加载数据库菜单失败:', error)
      ElMessage.error('加载失败：' + (error instanceof Error ? error.message : '未知错误'))
      isFromFrontendRoutes.value = true
      loadFrontendRoutes()
    } finally {
      loading.value = false
      loadingDatabase.value = false
    }
  }

  /**
   * 检查并同步：先检查差异，有差异则提示是否同步
   */
  const handleCheckAndSync = async (): Promise<void> => {
    try {
      syncing.value = true
      const result = await compareFrontendAndBackend()

      if (!result) {
        ElMessage.error('检查差异失败')
        return
      }

      const diffCount = result.frontendOnly.length + result.backendOnly.length

      if (diffCount === 0) {
        ElMessage.success('前后端菜单完全一致，无需同步！')
        return
      }

      diffData.value = {
        frontendCount: result.frontendMenus.length,
        backendCount: result.backendMenus.length,
        diffCount,
        frontendOnly: result.frontendOnly as AppRouteRecord[],
        backendOnly: result.backendOnly as unknown as AppRouteRecord[]
      }

      diffDialogVisible.value = true
      ElMessage.warning(`发现 ${diffCount} 处差异，请确认后同步`)
    } catch (error) {
      console.error('检查差异失败:', error)
      ElMessage.error('检查差异失败')
    } finally {
      syncing.value = false
    }
  }

  /**
   * 执行同步到数据库（从差异弹窗中调用）
   */
  const handleSyncAfterCheck = async (): Promise<void> => {
    try {
      syncing.value = true
      diffDialogVisible.value = false

      const { error } = await syncFrontendRoutePermissions({
        replace: true,
        syncRolePermissions: false,
        syncButtonPermissions: false
      })
      if (error) {
        throw error
      }
      ElMessage.success('同步成功！已将前端路由菜单写入数据库，未覆盖角色权限')

      await handleLoadFromDatabase()
    } catch (error) {
      console.error('同步失败:', error)
      ElMessage.error('同步失败，请确认 Supabase 已执行建表 SQL')
    } finally {
      syncing.value = false
    }
  }

  /**
   * 弹窗提交后刷新列表与侧栏
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const handleSubmit = async (_formData: any): Promise<void> => {
    if (isFromFrontendRoutes.value) {
      loadFrontendRoutes()
    } else {
      await handleLoadFromDatabase()
    }
    await refreshSidebarMenu()
  }

  /**
   * 删除菜单
   */
  const handleDeleteMenu = async (row: AppRouteRecord): Promise<void> => {
    try {
      await ElMessageBox.confirm('确定要删除该菜单吗？删除后无法恢复', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })
      const descendants = treeUtils.getDescendants(tableData.value, row.id as string, true) ?? []
      const ids = descendants
        .map((item) => item.id)
        .filter((id: string | undefined): id is string => id != null && String(id).trim() !== '')
      if (ids.length === 0) {
        ElMessage.error('未找到要删除的菜单')
        return
      }
      await deleteMenu({ ids })

      if (isFromFrontendRoutes.value) {
        loadFrontendRoutes()
      } else {
        await handleLoadFromDatabase()
      }
      await refreshSidebarMenu()
    } catch (error) {
      if (error !== 'cancel') {
        ElMessage.error(error instanceof Error ? error.message : '删除失败')
      }
    }
  }

  // 过滤后的表格数据
  const filteredTableData = computed(() => {
    const { menuType, status } = formFilters
    if (!menuType && !status) return tableData.value

    const flat = treeUtils.treeToList(tableData.value) as AppRouteRecord[]
    const filtered = flat.filter((row) => {
      const typeMatch = !menuType || row.type === menuType
      const enabled = row.meta?.isEnable !== false
      const statusMatch = !status || (status === '1' && enabled) || (status === '0' && !enabled)
      return typeMatch && statusMatch
    })
    return treeUtils.listToTree(
      filtered,
      (a, b) => (a.sort ?? 0) - (b.sort ?? 0)
    ) as AppRouteRecord[]
  })

  /**
   * 重置搜索条件
   */
  const handleReset = (): void => {
    Object.assign(formFilters, { ...initialSearchState })
    Object.assign(appliedFilters, { ...initialSearchState })
    if (isFromFrontendRoutes.value) {
      loadFrontendRoutes()
    } else {
      handleLoadFromDatabase()
    }
  }

  /**
   * 执行搜索
   */
  const handleSearch = (): void => {
    Object.assign(appliedFilters, { ...formFilters })
    if (isFromFrontendRoutes.value) {
      loadFrontendRoutes()
    } else {
      handleLoadFromDatabase()
    }
  }

  /**
   * 刷新菜单列表
   */
  const handleRefresh = (): void => {
    if (isFromFrontendRoutes.value) {
      loadFrontendRoutes()
    } else {
      handleLoadFromDatabase()
    }
  }

  /**
   * 同步按钮权限：将前端按钮权限码写入 Supabase，并自动过滤 R_USER 敏感权限
   */
  const handleSyncButtonPermissions = async (): Promise<void> => {
    try {
      syncing.value = true
      const { error } = await syncFrontendRoutePermissions({
        replace: true,
        syncRolePermissions: false,
        syncButtonPermissions: true
      })
      if (error) {
        throw error
      }
      ElMessage.success('按钮权限同步成功！R_USER 角色的敏感权限已被自动过滤')
    } catch (error) {
      console.error('按钮权限同步失败:', error)
      ElMessage.error('按钮权限同步失败，请确认 Supabase 连接正常')
    } finally {
      syncing.value = false
    }
  }

  return {
    // State
    loading,
    isExpanded,
    syncing,
    loadingDatabase,
    isFromFrontendRoutes,
    diffDialogVisible,
    diffData,
    dialogVisible,
    editData,
    lockMenuType,
    formFilters,
    appliedFilters,
    formItems,
    columnChecks,
    columns,
    tableData,
    filteredTableData,
    treeUtils,
    // Actions
    loadFrontendRoutes,
    handleLoadFromDatabase,
    handleCheckAndSync,
    handleSyncAfterCheck,
    handleSyncButtonPermissions,
    handleSubmit,
    handleDeleteMenu,
    handleReset,
    handleSearch,
    handleRefresh
  }
}
