<!-- 菜单管理页面 -->
<template>
  <div class="menu-page art-full-height">
    <!-- 页面标题 -->
    <div class="page-header mb-4">
      <h1 class="page-title">菜单管理</h1>
      <p class="page-desc">管理侧栏菜单与路由、目录/菜单/按钮及角色权限分配</p>
    </div>

    <!-- 搜索栏 -->
    <ArtSearchBar
      v-model="formFilters"
      :items="formItems"
      :show-expand="false"
      @reset="handleReset"
      @search="handleSearch"
    />

    <ElCard class="art-table-card menu-table-card" shadow="never">
      <ElAlert v-if="isFromFrontendRoutes" type="info" :closable="false" show-icon class="mb-4">
        <template #title>
          <strong>当前显示：前端路由配置</strong>
        </template>
        <div class="space-y-2">
          <p>当前显示的是前端路由文件（src/router/modules）中的菜单结构。</p>
          <p>
            点击
            <strong>检查并同步</strong> 可以对比前后端差异，并将前端路由同步到数据库菜单。<br />
            点击 <strong>查看数据库菜单</strong> 可以查看数据库中已保存的菜单数据。
          </p>
        </div>
      </ElAlert>
      <ElAlert v-else type="success" :closable="false" show-icon class="mb-4">
        <template #title>
          <strong>当前显示：数据库菜单数据</strong>
        </template>
        <div class="space-y-2">
          <p>当前显示的是数据库 <code>sys_menu</code> 表中的菜单数据，可以直接编辑、删除。</p>
          <p>
            点击
            <strong>检查并同步</strong>
            可以用前端路由配置覆盖数据库菜单（会删除数据库中多余的菜单），
            但不会覆盖角色菜单/按钮权限。
          </p>
        </div>
      </ElAlert>
      <!-- 表格头部 -->
      <ArtTableHeader
        v-model:columns="columnChecks"
        :show-zebra="false"
        :loading="loading"
        @refresh="handleRefresh"
      >
        <template #left>
          <ElButton v-ripple type="primary" :loading="syncing" @click="handleCheckAndSync">
            <template #icon>
              <ArtSvgIcon icon="ri:refresh-line" />
            </template>
            检查并同步
          </ElButton>
          <ElButton
            v-if="isFromFrontendRoutes"
            v-ripple
            type="success"
            plain
            :loading="loadingDatabase"
            @click="handleLoadFromDatabase"
          >
            <template #icon>
              <ArtSvgIcon icon="ri:database-2-line" />
            </template>
            查看数据库菜单
          </ElButton>
          <ElButton v-else v-ripple type="info" plain @click="loadFrontendRoutes">
            <template #icon>
              <ArtSvgIcon icon="ri:code-line" />
            </template>
            查看前端路由
          </ElButton>
          <ElButton v-ripple type="primary" plain @click="handleAddMenu"> 添加菜单 </ElButton>
          <ElButton v-ripple @click="toggleExpand">
            {{ isExpanded ? '收起' : '展开' }}
          </ElButton>
        </template>
      </ArtTableHeader>

      <div class="table-wrapper">
        <ArtTable
          ref="tableRef"
          table-layout="fixed"
          row-key="id"
          :loading="loading"
          :columns="columns"
          :data="filteredTableData"
          :stripe="false"
          :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
          :default-expand-all="false"
        >
          <template #operation="{ row }">
            <div class="flex items-center justify-end gap-1">
              <span v-if="isFromFrontendRoutes" class="text-gray-400 text-sm">仅查看</span>
              <template v-else-if="row.type === 'button'">
                <ArtButtonTable
                  type="edit"
                  permission="system:menu:edit"
                  @click="handleEditAuth(row)"
                />
                <ArtButtonTable
                  type="delete"
                  permission="system:menu:delete"
                  @click="handleDeleteMenu(row)"
                />
              </template>
              <template v-else>
                <ArtButtonTable
                  type="add"
                  permission="system:menu:add"
                  title="新增权限"
                  @click="handleAddAuth(row)"
                />
                <ArtButtonTable
                  type="edit"
                  permission="system:menu:edit"
                  @click="handleEditMenu(row)"
                />
                <ArtButtonTable
                  type="delete"
                  permission="system:menu:delete"
                  @click="handleDeleteMenu(row)"
                />
              </template>
            </div>
          </template>
        </ArtTable>
      </div>

      <!-- 菜单弹窗 -->
      <MenuDialog
        ref="menuDialogRef"
        v-model:visible="dialogVisible"
        :edit-data="editData"
        :lock-type="lockMenuType"
        @submit="handleSubmit as any"
      />

      <!-- 差异检查弹窗 -->
      <ElDialog v-model="diffDialogVisible" title="前后端菜单差异对比" width="800px" align-center>
        <div v-if="diffData" class="diff-dialog-content">
          <!-- 统计信息 -->
          <div class="stats-row">
            <div class="stat-item">
              <span class="stat-label">前端路由：</span>
              <span class="stat-value">{{ diffData.frontendCount }}</span>
            </div>
            <div class="stat-item">
              <span class="stat-label">数据库菜单：</span>
              <span class="stat-value">{{ diffData.backendCount }}</span>
            </div>
            <div class="stat-item">
              <span class="stat-label">差异数量：</span>
              <span class="stat-value" :class="{ 'text-danger': diffData.diffCount > 0 }">
                {{ diffData.diffCount }}
              </span>
            </div>
          </div>

          <ElDivider />

          <!-- 前端独有 -->
          <div v-if="diffData.frontendOnly.length > 0" class="diff-section">
            <div class="diff-title">
              <ArtSvgIcon icon="ri:add-circle-line" class="text-success" />
              <span>前端独有（将被添加到数据库）</span>
              <ElTag type="success" size="small">{{ diffData.frontendOnly.length }}</ElTag>
            </div>
            <div class="diff-list">
              <div v-for="item in diffData.frontendOnly" :key="item.id" class="diff-item">
                <ArtSvgIcon :icon="item.meta?.icon || 'ri:file-line'" class="item-icon" />
                <span class="item-title">{{ formatMenuTitle(item.meta?.title) }}</span>
                <ElTag size="small">{{ item.type }}</ElTag>
                <span class="item-path">{{ item.path }}</span>
              </div>
            </div>
          </div>

          <!-- 数据库独有 -->
          <div v-if="diffData.backendOnly.length > 0" class="diff-section">
            <div class="diff-title">
              <ArtSvgIcon icon="ri:delete-bin-line" class="text-danger" />
              <span>数据库独有（将被删除）</span>
              <ElTag type="danger" size="small">{{ diffData.backendOnly.length }}</ElTag>
            </div>
            <div class="diff-list">
              <div v-for="item in diffData.backendOnly" :key="item.id" class="diff-item">
                <ArtSvgIcon :icon="item.meta?.icon || 'ri:file-line'" class="item-icon" />
                <span class="item-title">{{ formatMenuTitle(item.meta?.title) }}</span>
                <ElTag size="small">{{ item.type }}</ElTag>
                <span class="item-path">{{ item.path }}</span>
              </div>
            </div>
          </div>

          <!-- 完全一致 -->
          <div v-if="diffData.diffCount === 0" class="no-diff">
            <ArtSvgIcon icon="ri:checkbox-circle-line" class="success-icon" />
            <div class="success-text">前后端菜单完全一致！</div>
          </div>
        </div>

        <template #footer>
          <ElButton @click="diffDialogVisible = false">取消</ElButton>
          <ElButton
            v-if="diffData && diffData.diffCount > 0"
            type="primary"
            :loading="syncing"
            @click="handleSyncAfterCheck"
          >
            确认同步
          </ElButton>
        </template>
      </ElDialog>
    </ElCard>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck
  import { nextTick } from 'vue'
  import { formatMenuTitle } from '@/utils/router'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import DictTag from '@/components/common/DictTag.vue'
  import { useTableColumns, useAppMode } from '@/hooks'
  import type { AppRouteRecord } from '@/types/router'
  import MenuDialog from './modules/menu-dialog.vue'
  import TreeUtils from '@/utils/tree'
  import { ElMessage, ElMessageBox, ElTag } from 'element-plus'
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
  import { compareFrontendAndBackend } from '@/utils/syncRoutes'

  defineOptions({ name: 'SystemMenu' })

  /**
   * 将前端路由配置转为菜单列表（与后台 menus 表结构兼容：id、parentId、path、meta、type、sort）
   * 与 syncRoutes.ts 中的 routesToMenuList 保持一致
   */
  function buildMenuListFromRoutes(
    routes: AppRouteRecord[] = routeModules,
    parentPath: string | null = null,
    startSort = 0
  ): Array<Record<string, any>> {
    const list: Array<Record<string, any>> = []
    if (!Array.isArray(routes)) return list

    routes.forEach((r, i) => {
      // 构建完整路径
      const pathSegment = r.path || ''
      const fullPath = parentPath
        ? `${parentPath.replace(/\/$/, '')}/${pathSegment.replace(/^\//, '')}`.replace(/\/+/g, '/')
        : pathSegment || '/'

      // 使用路径作为 ID
      const id = fullPath || `route-${parentPath}-${i}`

      // 判断是否有子菜单
      const hasChildren = !!(r.children && r.children.length > 0)

      // 确定类型
      let type = 'menu'
      if (hasChildren) {
        type = 'folder'
      } else if (r.meta?.isAuthButton) {
        type = 'button'
      }

      // 构建菜单项
      list.push({
        id,
        parentId: parentPath,
        path: fullPath, // 使用完整路径
        name: r.name || '',
        component: r.component ?? '',
        type,
        sort: startSort + i,
        meta: r.meta ?? {}
      })

      // 递归处理子菜单
      if (hasChildren && r.children) {
        list.push(...buildMenuListFromRoutes(r.children, fullPath, 0))
      }
    })
    return list
  }

  const treeUtils = new TreeUtils({
    idKey: 'id',
    parentKey: 'parentId',
    childrenKey: 'children',
    deepClone: true
  })

  // 状态管理
  const loading = ref(false)
  const isExpanded = ref(false)
  const tableRef = ref()
  const syncing = ref(false)
  const loadingDatabase = ref(false)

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
  const menuDialogRef = ref()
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

  onMounted(() => {
    // 默认显示前端路由配置
    loadFrontendRoutes()
  })

  /**
   * 获取菜单类型标签颜色
   * @param row 菜单行数据
   * @returns 标签颜色类型
   */
  const getMenuTypeTag = (
    row: AppRouteRecord
  ): 'primary' | 'success' | 'warning' | 'info' | 'danger' => {
    if (row.type === 'button') return 'danger'
    if (row.type === 'menu') return 'primary'
    if (row.meta?.link && row.meta?.isIframe) return 'success'
    if (row.meta?.link) return 'warning'
    return 'info'
  }

  /**
   * 获取菜单类型文本
   * @param row 菜单行数据
   * @returns 菜单类型文本
   */
  const getMenuTypeText = (row: AppRouteRecord): string => {
    if (row.type === 'button') return '按钮'
    if (row.type === 'folder') return '目录'
    if (row.meta?.link && row.meta?.isIframe) return '内嵌'
    if (row.path) return '菜单'
    if (row.meta?.link) return '外链'
    return '未知'
  }

  // 表格列配置
  const { columnChecks, columns } = useTableColumns(() => [
    {
      prop: 'meta.title',
      label: '菜单名称',
      minWidth: 160,
      formatter: (row: AppRouteRecord) => {
        const icon = row.meta?.icon
        const title = formatMenuTitle(row.meta?.title ?? (row as any).title)
        // 不显示图标，只显示文本（图标会被 Element Plus 树形表格的折叠符号替代）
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
        formatWithDayjs(
          (row as any)?.updateTime ?? (row as any)?.update_time ?? (row as any)?.updatedAt
        ) || '-'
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
   * 加载前端路由配置
   */
  const loadFrontendRoutes = (): void => {
    try {
      loading.value = true
      isFromFrontendRoutes.value = true

      let list = buildMenuListFromRoutes()

      // 应用搜索过滤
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

      // 打印详细信息到控制台

      if (result.frontendOnly.length > 0) {
      }
      if (result.backendOnly.length > 0) {
      }

      // 如果完全一致，直接提示
      if (diffCount === 0) {
        ElMessage.success('前后端菜单完全一致，无需同步！')
        return
      }

      // 显示差异数据
      diffData.value = {
        frontendCount: result.frontendMenus.length,
        backendCount: result.backendMenus.length,
        diffCount,
        frontendOnly: result.frontendOnly as AppRouteRecord[],
        backendOnly: result.backendOnly as unknown as AppRouteRecord[]
      }

      // 显示差异弹窗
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
   * 始终使用前端路由配置同步到数据库
   */
  const handleSyncAfterCheck = async (): Promise<void> => {
    try {
      syncing.value = true
      diffDialogVisible.value = false

      // 始终使用前端路由配置进行菜单同步，不覆盖角色菜单/按钮权限
      const { error } = await syncFrontendRoutePermissions({
        replace: true,
        syncRolePermissions: false,
        syncButtonPermissions: false
      })
      if (error) {
        throw error
      }
      ElMessage.success('同步成功！已将前端路由菜单写入数据库，未覆盖角色权限')

      // 同步后切换到数据库视图，显示同步结果
      await handleLoadFromDatabase()
    } catch (error) {
      console.error('同步失败:', error)
      ElMessage.error('同步失败，请确认 Supabase 已执行建表 SQL')
    } finally {
      syncing.value = false
    }
  }

  /**
   * 查看数据库菜单：从数据库加载菜单并显示
   */
  const handleLoadFromDatabase = async (): Promise<void> => {
    try {
      loading.value = true
      loadingDatabase.value = true

      // 从数据库加载菜单
      const res = await fetchGetMenuList({} as AppRouteRecord)
      const data = res?.data

      if (!data || (Array.isArray(data) && data.length === 0)) {
        ElMessage.warning('数据库中没有菜单数据，请先执行"检查并同步"')
        isFromFrontendRoutes.value = true
        loadFrontendRoutes()
        return
      }

      let list: AppRouteRecord[] = Array.isArray(data) ? (data as unknown as AppRouteRecord[]) : []

      // 应用搜索过滤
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

      // 刷新侧边栏菜单
      await refreshSidebarMenu()

      ElMessage.success(`已加载数据库菜单，共 ${list.length} 条`)
    } catch (error) {
      console.error('加载数据库菜单失败:', error)
      ElMessage.error('加载失败：' + (error instanceof Error ? error.message : '未知错误'))
      // 加载失败时回退到前端路由
      isFromFrontendRoutes.value = true
      loadFrontendRoutes()
    } finally {
      loading.value = false
      loadingDatabase.value = false
    }
  }

  // 过滤后的表格数据（按搜索条件：菜单类型、状态 做前端过滤，扁平后过滤再建树以保留结构）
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
   * 添加菜单
   */
  const handleAddMenu = (): void => {
    editData.value = undefined
    lockMenuType.value = false
    dialogVisible.value = true
    menuDialogRef.value.handleSetParent({
      menuTree: tableData.value
    })
  }

  /**
   * 添加权限按钮
   */
  const handleAddAuth = (row: AppRouteRecord): void => {
    editData.value = undefined
    lockMenuType.value = false
    menuDialogRef.value.handleSetParent({
      ...row,
      menuTree: tableData.value
    })
    dialogVisible.value = true
  }

  /**
   * 编辑菜单
   * @param row 菜单行数据
   */
  const handleEditMenu = (row: AppRouteRecord): void => {
    editData.value = row
    lockMenuType.value = true
    dialogVisible.value = true
    menuDialogRef.value.handleSetParent({
      ...row,
      menuTree: tableData.value
    })
  }

  /**
   * 编辑权限按钮
   * @param row 权限行数据
   */
  const handleEditAuth = (row: AppRouteRecord): void => {
    editData.value = row
    lockMenuType.value = false
    dialogVisible.value = true
    menuDialogRef.value.handleSetParent({
      ...row,
      menuTree: tableData.value
    })
  }

  /**
   * 菜单表单数据类型
   */
  interface MenuFormData {
    name: string
    path: string
    component?: string
    icon?: string
    roles?: string[]
    sort?: number
    [key: string]: unknown
  }

  /** 后端模式下刷新左侧菜单栏（新增/编辑/删除后调用）；仅在有有效数据时更新，避免接口空/失败时把侧栏清空 */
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
      // 接口失败时不更新侧栏，保留当前菜单，避免侧栏直接消失
    }
  }

  /**
   * 弹窗提交后刷新列表与侧栏（新增/编辑由 MenuDialog 内调用 addRMenu/editMenu）
   */
  const handleSubmit = async (_formData: MenuFormData): Promise<void> => {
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
        .map((item: AppRouteRecord) => item.id)
        .filter((id: string | undefined): id is string => id != null && String(id).trim() !== '')
      if (ids.length === 0) {
        ElMessage.error('未找到要删除的菜单')
        return
      }
      await deleteMenu({ ids })

      // 删除后刷新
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

  /**
   * 切换展开/收起所有菜单
   */
  const toggleExpand = (): void => {
    isExpanded.value = !isExpanded.value
    nextTick(() => {
      if (tableRef.value?.elTableRef && filteredTableData.value) {
        const processRows = (rows: AppRouteRecord[]) => {
          rows.forEach((row) => {
            if (row.children?.length) {
              tableRef.value.elTableRef.toggleRowExpansion(row, isExpanded.value)
              processRows(row.children)
            }
          })
        }
        processRows(filteredTableData.value as unknown as AppRouteRecord[])
      }
    })
  }

  /** 当前列表是否来自前端路由（后台无数据时的回退） */
  const isFromFrontendRoutes = ref(true) // 默认显示前端路由
</script>

<style scoped lang="scss">
  .menu-page {
    display: flex;
    flex-direction: column;
    height: 100%;
    padding: 0;
    overflow: hidden;
  }

  .page-header {
    flex-shrink: 0;

    .page-title {
      margin: 0;
      font-size: 20px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .page-desc {
      margin: 8px 0 0;
      font-size: 14px;
      color: var(--el-text-color-secondary);
    }
  }

  .art-table-card {
    display: flex;
    flex: 1;
    flex-direction: column;
    overflow: hidden;

    :deep(.el-card__body) {
      display: flex;
      flex: 1;
      flex-direction: column;
      overflow: auto;
    }
  }

  .menu-table-card {
    :deep(.el-card__body) {
      padding-bottom: 20px;
    }
  }

  .table-wrapper {
    flex: 1;
    margin-bottom: 20px;
    overflow: auto;
  }

  .diff-dialog-content {
    .stats-row {
      display: flex;
      gap: 20px;
      justify-content: space-around;
      margin-bottom: 20px;

      .stat-item {
        text-align: center;

        .stat-label {
          font-size: 14px;
          color: var(--el-text-color-secondary);
        }

        .stat-value {
          margin-left: 8px;
          font-size: 24px;
          font-weight: 600;
          color: var(--el-text-color-primary);

          &.text-danger {
            color: var(--el-color-danger);
          }
        }
      }
    }

    .diff-section {
      margin-bottom: 24px;

      .diff-title {
        display: flex;
        gap: 8px;
        align-items: center;
        margin-bottom: 12px;
        font-size: 16px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      .diff-list {
        display: flex;
        flex-direction: column;
        gap: 8px;
        max-height: 300px;
        overflow-y: auto;
      }

      .diff-item {
        display: flex;
        gap: 12px;
        align-items: center;
        padding: 12px;
        background: var(--el-fill-color-light);
        border-radius: 6px;

        .item-icon {
          font-size: 18px;
          color: var(--el-color-primary);
        }

        .item-title {
          font-weight: 500;
          color: var(--el-text-color-primary);
        }

        .item-path {
          margin-left: auto;
          font-family: monospace;
          font-size: 12px;
          color: var(--el-text-color-secondary);
        }
      }
    }

    .no-diff {
      display: flex;
      flex-direction: column;
      gap: 16px;
      align-items: center;
      justify-content: center;
      padding: 40px;

      .success-icon {
        font-size: 64px;
        color: var(--el-color-success);
      }

      .success-text {
        font-size: 18px;
        font-weight: 600;
        color: var(--el-color-success);
      }
    }
  }
</style>
