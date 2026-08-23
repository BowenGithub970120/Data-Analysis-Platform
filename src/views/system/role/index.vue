<template>
  <!--
    role/index.vue（阶段 3 收尾）

    角色管理主页 — 列表 + 4 个分配入口
    改造点：
    1. 行新增「分配用户」按钮（与「分配菜单」「分配按钮」并列）
    2. 行内 4 个动作：编辑 / 分配菜单 / 分配按钮 / 分配用户 / 删除
    3. 全部用 AuthButton 组件替代 v-auth（按钮级权限统一收口）
  -->
  <div class="art-page">
    <ArtSearchBar
      v-model="queryParams"
      :items="searchItems"
      @search="handleSearch"
      @reset="handleReset"
    />

    <ElCard class="art-table-card" shadow="never">
      <ArtTableHeader v-model:columns="columns" :loading="loading" @refresh="loadList">
        <template #left>
          <AuthButton type="primary" perm="iam:role:add" @click="onAdd">新增角色</AuthButton>
        </template>
      </ArtTableHeader>

      <ArtTable
        :data="list"
        :columns="columns"
        :loading="loading"
        :pagination="pagination"
        @pagination:size-change="onSizeChange"
        @pagination:current-change="onCurrentChange"
      >
        <template #action="{ row }">
          <div class="art-action-cell">
            <AuthButton link type="primary" perm="iam:role:edit" @click="onEdit(row as any)"
              >编辑</AuthButton
            >
            <AuthButton
              link
              type="primary"
              perm="iam:role:assign_menu"
              @click="onAssignMenu(row as any)"
              >分配菜单</AuthButton
            >
            <AuthButton
              link
              type="primary"
              perm="iam:role:assign_button"
              @click="onAssignButton(row as any)"
              >分配按钮</AuthButton
            >
            <AuthButton
              link
              type="warning"
              perm="iam:role:assign_user"
              @click="onAssignUser(row as any)"
              >分配用户</AuthButton
            >
            <AuthButton link type="danger" perm="iam:role:delete" @click="onDelete(row as any)"
              >删除</AuthButton
            >
          </div>
        </template>
      </ArtTable>
    </ElCard>

    <!-- 4 个对话框 -->
    <RoleEditDialog v-model="editVisible" :role="currentRole as any" @saved="loadList" />
    <RolePermissionDialog
      v-model="menuVisible"
      :role-id="currentRole?.role_id || ''"
      @saved="loadList"
    />
    <RoleButtonPermissionDialog
      v-model="buttonVisible"
      :role-id="currentRole?.role_id || ''"
      :role-code="currentRole?.role_code || ''"
      @saved="loadList"
    />
    <RoleAssignUsersDialog
      v-model="assignVisible"
      mode="role2user"
      :role-id="currentRole?.role_id || ''"
      :role-code="currentRole?.role_code || ''"
      @saved="loadList"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * 角色管理主页
   *
   * 关键设计：
   *  - 列表接口：GET /api/v1/system/roles/list
   *  - 4 个动作：编辑 / 分配菜单 / 分配按钮 / 分配用户（全部走 AuthButton）
   *  - 删除走二次确认
   */
  import { ref, reactive, onMounted } from 'vue'
  import { ElCard, ElMessage, ElMessageBox } from 'element-plus'
  import { useRouter } from 'vue-router'
  import AuthButton from '@/components/AuthButton.vue'
  import ArtSearchBar from '@/components/core/forms/art-search-bar/index.vue'
  import ArtTableHeader from '@/components/core/tables/art-table-header/index.vue'
  import ArtTable from '@/components/core/tables/art-table/index.vue'
  import RoleEditDialog from './modules/role-edit-dialog.vue'
  import RolePermissionDialog from './modules/role-permission-dialog.vue'
  import RoleButtonPermissionDialog from './modules/role-button-permission-dialog.vue'
  import RoleAssignUsersDialog from './modules/role-assign-users-dialog.vue'
  import { fetchGetRoleList, deleteRole } from '@/api/system/system-manage-roles'

  interface RoleItem {
    role_id: string
    role_code: string
    role_name: string
    description?: string
    enabled: boolean
    user_count?: number
    created_at?: string
    updated_at?: string
    // 兼容 RoleListItem 字段（camelCase）以便透传给 role-edit-dialog
    id?: string
    roleName?: string
    roleCode?: string
  }

  const _router = useRouter()
  const list = ref<RoleItem[]>([])
  const loading = ref<boolean>(false)
  const pagination = reactive({ current: 1, size: 20, total: 0 })
  const queryParams = reactive({ keyword: '' })

  const currentRole = ref<RoleItem | null>(null)
  const editVisible = ref<boolean>(false)
  const menuVisible = ref<boolean>(false)
  const buttonVisible = ref<boolean>(false)
  const assignVisible = ref<boolean>(false)

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const searchItems: any[] = [
    { prop: 'keyword', label: '关键字', component: 'ElInput', placeholder: '角色名 / 编码' }
  ]

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const columns = ref<any[]>([
    { prop: 'roleName', label: '角色名', width: 160 },
    { prop: 'roleCode', label: '编码', width: 140 },
    { prop: 'description', label: '描述', minWidth: 200 },
    { prop: 'userCount', label: '用户数', width: 80, align: 'center' },
    {
      prop: 'enabled',
      label: '状态',
      width: 80,
      align: 'center',
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (row: any) => (row.enabled ? '启用' : '禁用')
    },
    {
      prop: 'createdAt',
      label: '创建时间',
      width: 180,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (row: any) => formatTime(row.createdAt)
    },
    { prop: 'action', label: '操作', width: 380, fixed: 'right', useSlot: true }
  ])

  function formatTime(val: string | undefined | null): string {
    if (!val) return '-'
    try {
      const d = new Date(val)
      if (isNaN(d.getTime())) return val
      return (
        d.toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' }) +
        ' ' +
        d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
      )
    } catch {
      return val
    }
  }

  async function loadList(): Promise<void> {
    loading.value = true
    try {
      // 实际 API: fetchGetRoleList({ roleName, roleCode, description, enabled, startTime, endTime, from, to })
      const from = (pagination.current - 1) * pagination.size
      const to = from + pagination.size - 1
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const res: any = await fetchGetRoleList({
        roleName: queryParams.keyword,
        from,
        to
      })
      // 处理错误
      if (res.error) {
        console.error('[role/index] Supabase error:', res.error)
        ElMessage.error('加载角色列表失败: ' + (res.error?.message || JSON.stringify(res.error)))
        list.value = []
        pagination.total = 0
        return
      }
      // 响应可能是 { data, total } 或 { data: { list, total } }，兼容两种
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const payload: any = res.data
      if (Array.isArray(payload)) {
        list.value = payload as RoleItem[]
        pagination.total = res.total ?? payload.length
      } else {
        list.value = (payload?.list || payload?.data || []) as RoleItem[]
        pagination.total = payload?.total ?? res.total ?? list.value.length
      }
    } catch (err) {
      console.error('[role/index] loadList failed:', err)
      ElMessage.error('加载角色列表失败')
    } finally {
      loading.value = false
    }
  }

  function onAdd(): void {
    currentRole.value = null
    editVisible.value = true
  }

  function onEdit(row: RoleItem): void {
    currentRole.value = row
    editVisible.value = true
  }

  function onAssignMenu(row: RoleItem): void {
    currentRole.value = row
    menuVisible.value = true
  }

  function onAssignButton(row: RoleItem): void {
    currentRole.value = row
    buttonVisible.value = true
  }

  function onAssignUser(row: RoleItem): void {
    currentRole.value = row
    assignVisible.value = true
  }

  async function onDelete(row: RoleItem): Promise<void> {
    try {
      await ElMessageBox.confirm(`确认删除角色「${row.role_name}」？`, '删除确认', {
        type: 'warning',
        confirmButtonText: '确认删除',
        cancelButtonText: '取消'
      })
      // deleteRole 接收 RoleListItem 对象（含 id 字段）
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      await deleteRole({ id: row.role_id } as any)
      ElMessage.success('删除成功')
      loadList()
    } catch (err) {
      if (err !== 'cancel') {
        console.error('[role/index] delete failed:', err)
        ElMessage.error('删除失败')
      }
    }
  }

  function handleSearch(): void {
    pagination.current = 1
    loadList()
  }

  function handleReset(): void {
    queryParams.keyword = ''
    pagination.current = 1
    loadList()
  }

  function onSizeChange(size: number): void {
    pagination.size = size
    pagination.current = 1
    loadList()
  }

  function onCurrentChange(page: number): void {
    pagination.current = page
    loadList()
  }

  onMounted(() => {
    loadList()
  })
</script>

<style scoped lang="scss">
  .art-page {
    padding: 16px;
  }

  .art-table-card {
    margin-top: 12px;
  }

  .art-action-cell {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
</style>
