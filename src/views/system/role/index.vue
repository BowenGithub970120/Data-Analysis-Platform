<!-- 角色管理页面 -->
<template>
  <div class="art-full-height">
    <RoleSearch
      v-show="showSearchBar"
      v-model="searchForm"
      @search="handleSearch"
      @reset="resetSearchParams"
    ></RoleSearch>

    <ElCard
      class="art-table-card"
      shadow="never"
      :style="{ 'margin-top': showSearchBar ? '12px' : '0' }"
    >
      <ArtTableHeader
        v-model:columns="columnChecks"
        v-model:show-search-bar="showSearchBar"
        :loading="loading"
        @refresh="refreshData"
      >
        <template #left>
          <ElSpace wrap>
            <ElButton v-ripple v-auth="'system:role:add'" @click="showDialog('add')"
              >新增角色</ElButton
            >
          </ElSpace>
        </template>
      </ArtTableHeader>

      <!-- 表格 -->
      <ArtTable
        table-layout="fixed"
        :loading="loading"
        :data="data as any"
        :columns="columns"
        :pagination="pagination"
        @pagination:size-change="handleSizeChange"
        @pagination:current-change="handleCurrentChange"
      >
      </ArtTable>
    </ElCard>

    <!-- 角色编辑弹窗 -->
    <RoleEditDialog
      v-model="dialogVisible"
      :dialog-type="dialogType"
      :role-data="currentRoleData"
      @success="refreshData"
    />

    <!-- 菜单权限弹窗 -->
    <RolePermissionDialog
      v-model="permissionDialog"
      :role-data="currentRoleData"
      @success="onPermissionSuccess"
    />

    <!-- 按钮权限弹窗 -->
    <RoleButtonPermissionDialog
      v-model="buttonPermissionDialog"
      :role-data="currentRoleData"
      @success="refreshData"
    />
  </div>
</template>

<script setup lang="ts">
  import { nextTick } from 'vue'
  import { type ButtonMoreItem } from '@/components/core/forms/art-button-more/index.vue'
  import { useTable, useAppMode, useAuth } from '@/hooks'
  import { fetchGetRoleList, fetchCurrentUserMenu } from '@/api/system/system-manage'
  import ArtButtonMore from '@/components/core/forms/art-button-more/index.vue'
  import RoleSearch from './modules/role-search.vue'
  import RoleEditDialog from './modules/role-edit-dialog.vue'
  import RolePermissionDialog from './modules/role-permission-dialog.vue'
  import RoleButtonPermissionDialog from './modules/role-button-permission-dialog.vue'
  import DictTag from '@/components/common/DictTag.vue'
  import { ElTag, ElMessageBox } from 'element-plus'
  import { formatWithDayjs } from '@/utils/time'
  import { pageInfoHandler } from '@utils/table/tableUtils'
  import { useMenuStore } from '@/store/modules/menu'
  import TreeUtils from '@/utils/tree'
  import type { AppRouteRecord } from '@/types/router'
  import { DictType } from '@/enums/dictEnum'

  import { deleteRole } from '@/api/system/system-manage'
  import { type ColumnOption } from '@/types'

  const { isAdmin } = useAuth()

  const treeUtils = new TreeUtils({
    idKey: 'id',
    parentKey: 'parentId',
    childrenKey: 'children',
    deepClone: true
  })

  defineOptions({ name: 'SystemRole' })

  type RoleListItem = Api.SystemManage.RoleListItem

  // 搜索表单
  const searchForm = ref({
    roleName: undefined,
    roleCode: undefined,
    description: undefined,
    enabled: undefined,
    daterange: undefined
  })

  const showSearchBar = ref(false)

  const dialogVisible = ref(false)
  const permissionDialog = ref(false)
  const buttonPermissionDialog = ref(false)
  const currentRoleData = ref<RoleListItem | undefined>(undefined)

  const {
    columns,
    columnChecks,
    data,
    loading,
    pagination,
    getData,
    searchParams,
    resetSearchParams,
    handleSizeChange,
    handleCurrentChange,
    refreshData
  } = useTable({
    // 核心配置
    core: {
      apiFn: (params) => handleGetRoleList(params),
      apiParams: {
        current: 1,
        size: 20
      },
      // 排除 apiParams 中的属性
      excludeParams: ['daterange'],
      columnsFactory: (): ColumnOption[] => [
        {
          prop: 'roleName',
          label: '角色信息',
          minWidth: 220,
          formatter: (row: RoleListItem) =>
            h('div', { class: 'flex flex-col' }, [
              h('span', { class: 'font-medium' }, row.roleName || '-'),
              h(
                'span',
                { class: 'text-xs text-[var(--el-text-color-secondary)] mt-1' },
                row.roleCode || '-'
              )
            ])
        },
        {
          prop: 'description',
          label: '角色描述',
          minWidth: 150,
          showOverflowTooltip: true
        },
        {
          prop: 'enabled',
          label: '角色状态',
          width: 100,
          formatter: (row: RoleListItem) => {
            return h(DictTag, {
              dictType: DictType.ROLE_STATUS,
              value: row.enabled ? '1' : '0'
            })
          }
        },
        {
          prop: 'createTime',
          label: '创建日期',
          width: 180,
          sortable: true,
          formatter: (row: RoleListItem) => formatWithDayjs(row.createTime)
        },
        ...(isAdmin()
          ? [
              {
                prop: 'operation',
                label: '操作',
                width: 80,
                formatter: (row: RoleListItem) =>
                  h('div', [
                    h(ArtButtonMore, {
                      list: [
                        {
                          key: 'permission',
                          label: '菜单权限',
                          icon: 'ri:menu-line',
                          auth: 'system:role:edit'
                        },
                        {
                          key: 'button-permission',
                          label: '按钮权限',
                          icon: 'ri:checkbox-multiple-line',
                          auth: 'system:role:edit'
                        },
                        {
                          key: 'edit',
                          label: '编辑角色',
                          icon: 'ri:edit-2-line',
                          auth: 'system:role:edit'
                        },
                        {
                          key: 'delete',
                          label: '删除角色',
                          icon: 'ri:delete-bin-4-line',
                          color: '#f56c6c',
                          auth: 'system:role:delete'
                        }
                      ],
                      onClick: (item: ButtonMoreItem) => buttonMoreClick(item, row)
                    })
                  ])
              }
            ]
          : [])
      ]
    }
  })

  const dialogType = ref<'add' | 'edit'>('add')

  const showDialog = (type: 'add' | 'edit', row?: RoleListItem) => {
    dialogVisible.value = true
    dialogType.value = type
    currentRoleData.value = row
  }

  /**
   * 搜索处理
   * @param params 搜索参数
   */
  const handleSearch = (params: Record<string, any>) => {
    // 处理日期区间参数，把 daterange 转换为 startTime 和 endTime
    const { daterange, ...filtersParams } = params
    const [startTime, endTime] = Array.isArray(daterange) ? daterange : [null, null]

    // 搜索参数赋值
    Object.assign(searchParams, { ...filtersParams, startTime, endTime })
    getData()
  }

  const buttonMoreClick = (item: ButtonMoreItem, row: RoleListItem) => {
    switch (item.key) {
      case 'permission':
        showPermissionDialog(row)
        break
      case 'button-permission':
        showButtonPermissionDialog(row)
        break
      case 'edit':
        showDialog('edit', row)
        break
      case 'delete':
        handleDeleteRole(row)
        break
    }
  }

  const showPermissionDialog = (row?: RoleListItem) => {
    permissionDialog.value = true
    currentRoleData.value = row
  }

  const showButtonPermissionDialog = (row?: RoleListItem) => {
    buttonPermissionDialog.value = true
    currentRoleData.value = row
  }

  const getRoleSummary = (row: RoleListItem) => `${row.roleCode || '-'} · ${row.roleName || '-'}`

  /** 后端模式下刷新左侧菜单栏（保存角色菜单权限后调用） */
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
      // 接口失败时不更新侧栏，保留当前菜单
    }
  }

  /** 保存菜单权限成功后：刷新角色列表并刷新侧栏菜单 */
  const onPermissionSuccess = async () => {
    await refreshData()
    await refreshSidebarMenu()
  }

  const handleDeleteRole = (row: RoleListItem) => {
    ElMessageBox.confirm(`确定删除角色 "${getRoleSummary(row)}" 吗？此操作不可恢复！`, '删除确认', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
      .then(async () => {
        await deleteRole(row)
        await refreshData()
      })
      .catch(() => {
        ElMessage.info('已取消删除')
      })
  }

  const handleGetRoleList = async (requestParams?: Record<string, any>) => {
    const base = requestParams ?? searchParams
    const { roleName, roleCode, description, enabled, startTime, endTime, current, size } =
      base as any
    const { from, to } = pageInfoHandler(
      current != null && size != null ? { current, size } : pagination
    )
    const params = {
      roleName,
      roleCode,
      description,
      enabled,
      startTime,
      endTime,
      from,
      to
    }
    return await fetchGetRoleList(params)
  }
</script>
