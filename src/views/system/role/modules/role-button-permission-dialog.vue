<template>
  <!--
    role-button-permission-dialog.vue（阶段 3.2）

    按钮权限分配对话框
    改造点：
    1. 左侧菜单树 / 右侧该菜单下的按钮清单
    2. 按钮清单从后端动态拉取（GET /iam/permissions/list?menu_path=...），
       不再读静态 BUTTON_PERMISSION_CONFIG
    3. 全选 / 反选 / 按 action 过滤
  -->
  <ElDialog
    v-model="visible"
    title="分配按钮权限"
    width="1200px"
    :close-on-click-modal="false"
    @open="onOpen"
    @close="onClose"
  >
    <div class="rb-layout">
      <!-- 左侧菜单树 -->
      <aside class="rb-aside">
        <ElInput
          v-model="menuKeyword"
          placeholder="搜索菜单"
          clearable
          size="small"
          class="rb-search"
        />
        <ElTree
          ref="menuTreeRef"
          :data="menuTree"
          :props="{ label: 'title' }"
          node-key="id"
          highlight-current
          :filter-node-method="filterMenuNode"
          class="rb-menu-tree"
          @node-click="onMenuClick"
        />
      </aside>

      <!-- 右侧按钮清单 -->
      <main class="rb-main">
        <div class="rb-toolbar">
          <div class="rb-toolbar__left">
            <span class="rb-current-menu">{{ currentMenu?.title || '请选择左侧菜单' }}</span>
          </div>
          <div class="rb-toolbar__right">
            <ElSelect
              v-model="actionFilter"
              placeholder="按 action 过滤"
              clearable
              size="small"
              class="rb-action-filter"
            >
              <ElOption v-for="a in allActions" :key="a" :label="a" :value="a" />
            </ElSelect>
            <ElButton size="small" @click="onSelectAll">全选</ElButton>
            <ElButton size="small" @click="onSelectNone">反选</ElButton>
          </div>
        </div>

        <ElTable
          ref="tableRef"
          :data="filteredPerms"
          border
          stripe
          height="440"
          class="rb-table"
          @selection-change="onSelectionChange"
        >
          <ElTableColumn type="selection" width="48" />
          <ElTableColumn label="权限码" min-width="240">
            <template #default="{ row }">
              <code class="rb-code">{{ row.code }}</code>
            </template>
          </ElTableColumn>
          <ElTableColumn label="说明" min-width="160">
            <template #default="{ row }">
              <span>{{ formatPermDesc(row as any) }}</span>
            </template>
          </ElTableColumn>
        </ElTable>

        <div class="rb-footer">
          <span
            >已选 <b>{{ selectedPerms.length }}</b> / {{ filteredPerms.length }} 个权限</span
          >
        </div>
      </main>
    </div>

    <template #footer>
      <ElButton @click="onClose">取消</ElButton>
      <ElButton type="primary" :loading="saving" @click="onSave">保存</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  /**
   * 按钮权限对话框
   *
   * 数据流：
   *  1. onOpen → 加载菜单树 + 全量 iam_permissions
   *  2. 用户点击菜单 → 过滤出该菜单下的权限（按 path 前缀）
   *  3. onSave → 把所有已选 button_key 回写 sys_role_button_permissions
   *
   * 关键设计：
   *  - 按钮清单从后端动态拉取（iam_permissions 表），不再读静态 TS 配置
   *  - 全选 / 反选只针对当前菜单下的按钮
   *  - action 过滤支持跨菜单筛选
   */
  import { ref, computed, nextTick } from 'vue'
  import {
    ElDialog,
    ElTree,
    ElButton,
    ElInput,
    ElSelect,
    ElOption,
    ElTable,
    ElTableColumn,
    ElMessage
  } from 'element-plus'
  import {
    fetchGetEnableMenuList,
    getRoleButtonPermissions,
    saveRoleButtonPermissions
  } from '@/api/system/system-manage-menus'
  import { fetchAllPermissions } from '@/api/system/system-manage-permissions'
  import { formatMenuTitle } from '@/utils/router'

  interface MenuNode {
    id: string
    title: string
    path: string
    type: 'menu' | 'folder' | 'button'
    parent_id?: string | null
    children?: MenuNode[]
  }

  interface PermItem {
    code: string
    name: string
    domain: string
    resource: string
    action: string
    method: string
    path: string
  }

  const props = defineProps<{
    modelValue: boolean
    roleId: string
    roleCode?: string
  }>()

  const isSuperAdmin = computed(() => props.roleCode === 'R_SUPER')

  const emit = defineEmits<{
    (e: 'update:modelValue', v: boolean): void
    (e: 'saved'): void
  }>()

  const visible = computed({
    get: () => props.modelValue,
    set: (v) => emit('update:modelValue', v)
  })

  const menuTree = ref<MenuNode[]>([])
  const menuKeyword = ref<string>('')
  const allPerms = ref<PermItem[]>([])
  const currentMenu = ref<MenuNode | null>(null)
  const actionFilter = ref<string>('')
  const selectedPerms = ref<PermItem[]>([])
  const saving = ref<boolean>(false)

  const menuTreeRef = ref<InstanceType<typeof ElTree>>()
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const tableRef = ref<any>()

  const allActions = computed<string[]>(() => {
    return [...new Set(allPerms.value.map((p) => p.action))].sort()
  })

  const filteredPerms = computed<PermItem[]>(() => {
    let list = allPerms.value
    if (currentMenu.value) {
      // 按 domain 前缀过滤（因 fallback 数据无 path，改用 code 前缀匹配）
      const menuPath = currentMenu.value.path
      list = list.filter((p) => {
        // 优先用 path 匹配
        if (p.path && p.path.startsWith(menuPath)) return true
        // fallback: code 的第一段（domain）匹配菜单 path 第一个路径段
        const menuFirstSeg = menuPath.split('/').filter(Boolean)[0] || ''
        if (menuFirstSeg && p.code.startsWith(menuFirstSeg + ':')) return true
        return false
      })
    }
    if (actionFilter.value) {
      list = list.filter((p) => p.action === actionFilter.value)
    }
    return list
  })

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  function filterMenuNode(value: string, data: any): boolean {
    if (!value) return true
    return data.title.toLowerCase().includes(value.toLowerCase())
  }

  async function onOpen(): Promise<void> {
    menuKeyword.value = ''
    actionFilter.value = ''
    currentMenu.value = null
    try {
      // 复用现有 API：菜单用 fetchGetEnableMenuList，权限用 fetchAllPermissions
      const [treeRes, permsRes] = await Promise.all([
        fetchGetEnableMenuList(),
        fetchAllPermissions()
      ])
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
      const rawList = (treeRes.data || []) as any[]
      menuTree.value = buildTree(rawList)
      allPerms.value = (permsRes.data || []) as PermItem[]

      if (isSuperAdmin.value) {
        // R_SUPER 默认全选所有权限
        preSelected.value = new Set(allPerms.value.map((p) => p.code))
      } else {
        // 拉取当前角色已选的 button_key
        const bpRes = await getRoleButtonPermissions({ roleId: props.roleId })
        const bpKeys = (bpRes.data || []) as string[]
        preSelected.value = new Set(bpKeys)
      }

      // 默认选中第一个菜单并回填勾选状态
      if (menuTree.value.length > 0) {
        currentMenu.value = menuTree.value[0]
        await nextTick()
        await nextTick() // 双重 nextTick 确保表格渲染完成
        restoreSelections()
      }
    } catch (err) {
      console.error('[role-button-permission-dialog] load failed:', err)
      ElMessage.error('加载失败')
    }
  }

  const preSelected = ref<Set<string>>(new Set())

  const ACTION_LABELS: Record<string, string> = {
    add: '新增',
    edit: '编辑',
    delete: '删除',
    export: '导出',
    import: '导入',
    view: '查看',
    manage: '管理',
    save: '保存',
    run: '执行',
    stop: '停止',
    refresh: '刷新',
    search: '搜索',
    calculate: '计算',
    trade: '交易',
    cancel: '撤销',
    compare: '对比',
    history: '历史',
    optimization: '优化',
    version: '版本',
    backtest: '回测',
    operation: '操作',
    publish: '发布'
  }

  function formatPermDesc(row: PermItem): string {
    // 如 quant-analysis:strategy:add → 策略-新增
    const parts = row.code.split(':')
    if (parts.length >= 3) {
      const resource = parts[1] // strategy
      const action = parts[2] // add
      const actionLabel = ACTION_LABELS[action] || action
      return `${resource}-${actionLabel}`
    }
    return row.code
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  function buildTree(list: any[]): MenuNode[] {
    const map = new Map<string, MenuNode>()
    list.forEach((m) => {
      // 用 formatMenuTitle 翻译 i18n key（如 menus.quantAnalysis.dashboard → 量化仪表盘）
      const displayTitle = formatMenuTitle(m.name || m.meta?.title || m.path || '')
      map.set(m.id, {
        id: m.id,
        title: displayTitle,
        path: m.path || '',
        type: (m.parent_id ? 'menu' : 'folder') as 'menu' | 'folder',
        children: []
      })
    })
    const roots: MenuNode[] = []
    map.forEach((node) => {
      if (node.parent_id && map.has(node.parent_id)) {
        map.get(node.parent_id)!.children!.push(node)
      } else {
        roots.push(node)
      }
    })
    return roots
  }

  function onMenuClick(node: MenuNode): void {
    currentMenu.value = node
    // 切换菜单后回填已选中的权限
    restoreSelections()
  }

  function restoreSelections(): void {
    nextTick(() => {
      filteredPerms.value.forEach((row) => {
        const shouldSelect = preSelected.value.has(row.code)
        tableRef.value?.toggleRowSelection(row, shouldSelect)
      })
    })
  }

  function onSelectionChange(rows: PermItem[]): void {
    selectedPerms.value = rows
  }

  function onSelectAll(): void {
    tableRef.value?.toggleAllSelection()
  }

  function onSelectNone(): void {
    filteredPerms.value.forEach((row) => {
      tableRef.value?.toggleRowSelection(row, false)
    })
  }

  function onClose(): void {
    visible.value = false
    currentMenu.value = null
    selectedPerms.value = []
    preSelected.value = new Set()
  }

  async function onSave(): Promise<void> {
    saving.value = true
    try {
      const keys = selectedPerms.value.map((p) => p.code)
      // 复用现有 saveRoleButtonPermissions
      await saveRoleButtonPermissions({ roleId: props.roleId, buttonPermissions: keys })
      // 强制刷新后端权限缓存（避免该角色下用户仍持有旧 buttonPermissions）
      try {
        const { refreshUserButtonPermissions } = await import('@/api/auth/auth')
        await refreshUserButtonPermissions()
      } catch (refreshErr) {
        console.warn('[role-button-permission-dialog] refresh-perms skipped:', refreshErr)
      }
      ElMessage.success('按钮权限已保存')
      emit('saved')
      onClose()
    } catch (err) {
      console.error('[role-button-permission-dialog] save failed:', err)
      ElMessage.error('保存失败')
    } finally {
      saving.value = false
    }
  }
</script>

<style scoped lang="scss">
  .rb-layout {
    display: flex;
    gap: 16px;
    height: 520px;
  }

  .rb-aside {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    width: 260px;
    padding-right: 12px;
    border-right: 1px solid var(--el-border-color-lighter, #ebeef5);
  }

  .rb-search {
    margin-bottom: 8px;
  }

  .rb-menu-tree {
    flex: 1;
    overflow-y: auto;
  }

  .rb-main {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-width: 0;
  }

  .rb-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;

    &__left {
      display: flex;
      gap: 8px;
      align-items: center;
    }

    &__right {
      display: flex;
      gap: 8px;
      align-items: center;
    }
  }

  .rb-current-menu {
    font-size: 14px;
    font-weight: 600;
  }

  .rb-action-filter {
    width: 140px;
  }

  .rb-table {
    flex: 1;
  }

  .rb-code {
    font-family: SFMono-Regular, Consolas, monospace;
    font-size: 12px;
    color: var(--el-color-primary, #409eff);
  }

  .rb-footer {
    margin-top: 8px;
    font-size: 13px;
    color: var(--text-secondary, #606266);
    text-align: right;

    b {
      color: var(--el-color-primary, #409eff);
    }
  }
</style>
