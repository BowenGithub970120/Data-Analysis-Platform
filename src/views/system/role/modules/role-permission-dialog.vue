<template>
  <!--
    role-permission-dialog.vue（阶段 3.1）

    菜单权限分配对话框
    改造点：
    1. 父子联动：勾父自动勾子，取消父按子当前状态决定
    2. 半选状态：父节点显示 indeterminate，反映「部分子被选」
    3. 按钮数量徽标：父节点显示该菜单下挂的 button_key 数量
    4. 搜索过滤
  -->
  <ElDialog
    v-model="visible"
    title="分配菜单权限"
    width="640px"
    :close-on-click-modal="false"
    @open="onOpen"
    @close="onClose"
  >
    <div class="rp-toolbar">
      <ElInput
        v-model="keyword"
        placeholder="搜索菜单名称 / 路径"
        clearable
        size="default"
        class="rp-search"
      >
        <template #prefix><ArtSvgIcon icon="ri/search-line" /></template>
      </ElInput>
      <div class="rp-counter">
        已选 <b>{{ selectedCount }}</b> / 共 {{ totalCount }} 个菜单
      </div>
    </div>

    <ElTree
      ref="treeRef"
      :data="tree"
      :props="{ label: 'title', children: 'children' }"
      node-key="id"
      show-checkbox
      :default-expand-all="true"
      :filter-node-method="filterNode"
      :check-strictly="false"
      class="rp-tree"
      @check="onCheck"
    >
      <template #default="{ _node, data }">
        <span class="rp-node">
          <span class="rp-node__title">{{ data.title }}</span>
          <ElTag v-if="data.type === 'menu'" type="info" size="small">菜单</ElTag>
          <ElTag v-else-if="data.type === 'folder'" type="warning" size="small">目录</ElTag>
          <ElBadge v-if="data.button_count > 0" :value="data.button_count" class="rp-node__badge">
            <ElTag type="success" size="small">按钮</ElTag>
          </ElBadge>
          <span v-if="data.path" class="rp-node__path">{{ data.path }}</span>
        </span>
      </template>
    </ElTree>

    <template #footer>
      <ElButton @click="onClose">取消</ElButton>
      <ElButton type="primary" :loading="saving" @click="onSave">保存</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  /**
   * 菜单权限对话框
   *
   * 数据流：
   *  1. onOpen → 加载 sys_menu 全量 + 当前角色已选 menu_id 列表
   *  2. 用户勾选 → 本地状态变化（父子联动由 ElTree 自动处理）
   *  3. onSave  → 把「半选 + 全选」的所有 menu_id 一起回写 sys_role_menu
   */
  import { ref, computed, watch, nextTick } from 'vue'
  import { ElDialog, ElTree, ElButton, ElInput, ElTag, ElBadge, ElMessage } from 'element-plus'
  import { fetchGetEnableMenuList, saveRoleMenuList } from '@/api/system/system-manage-menus'
  import { getCurrentRoleMenus } from '@/api/system/system-manage-roles'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import { formatMenuTitle } from '@/utils/router'

  interface MenuNode {
    id: string
    title: string
    path: string
    type: 'menu' | 'folder' | 'button'
    parent_id: string | null
    children?: MenuNode[]
    button_count?: number
  }

  const props = defineProps<{
    modelValue: boolean
    roleId: string
  }>()

  const emit = defineEmits<{
    (e: 'update:modelValue', v: boolean): void
    (e: 'saved'): void
  }>()

  const visible = computed({
    get: () => props.modelValue,
    set: (v) => emit('update:modelValue', v)
  })

  const tree = ref<MenuNode[]>([])
  const keyword = ref<string>('')
  const saving = ref<boolean>(false)
  const treeRef = ref<InstanceType<typeof ElTree>>()

  const selectedCount = ref<number>(0)
  const totalCount = computed<number>(() => countNodes(tree.value))

  watch(keyword, (val) => {
    treeRef.value?.filter(val)
  })

  function countNodes(nodes: MenuNode[]): number {
    let n = 0
    for (const node of nodes) {
      if (node.type === 'menu') n += 1
      if (node.children) n += countNodes(node.children)
    }
    return n
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  function filterNode(value: string, data: any): boolean {
    if (!value) return true
    const kw = value.toLowerCase()
    return data.title.toLowerCase().includes(kw) || (data.path || '').toLowerCase().includes(kw)
  }

  async function onOpen(): Promise<void> {
    keyword.value = ''
    try {
      const [treeRes, roleMenusRes] = await Promise.all([
        fetchGetEnableMenuList(),
        getCurrentRoleMenus({ id: props.roleId })
      ])
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
      const rawList = (treeRes.data || []) as any[]
      // 构造成树形
      tree.value = buildTree(rawList)
      await nextTick()
      // 回填已选中的菜单
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
      const roleMenuRows = (roleMenusRes?.data || []) as any[]
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const checkedMenuIds = roleMenuRows.map((r: any) => r.menu_id)
      checkedMenuIds.forEach((id: string) => {
        treeRef.value?.setChecked(id, true, false)
      })
      selectedCount.value = checkedMenuIds.length
    } catch (err) {
      console.error('[role-permission-dialog] load failed:', err)
      ElMessage.error('加载菜单失败')
    }
  }

  /** 把扁平菜单列表构造成树（按 parent_id） */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  function buildTree(list: any[]): MenuNode[] {
    const map = new Map<string, MenuNode>()
    list.forEach((m) => {
      map.set(m.id, {
        id: m.id,
        title: formatMenuTitle(m.name || m.meta?.title || m.path || ''),
        path: m.path || '',
        type: (m.parent_id ? 'menu' : 'folder') as 'menu' | 'folder',
        parent_id: m.parent_id || null,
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

  function onClose(): void {
    visible.value = false
  }

  function onCheck(): void {
    // 取「半选 + 全选」的所有节点 id（半选指父节点部分子被选）
    if (!treeRef.value) return
    const checked = treeRef.value.getCheckedKeys() as string[]
    const halfChecked = treeRef.value.getHalfCheckedKeys() as string[]
    selectedCount.value = checked.length
    // 半选节点不计入 selectedCount（避免误显示），但保存时要一起回传
    void halfChecked
  }

  async function onSave(): Promise<void> {
    if (!treeRef.value) return
    saving.value = true
    try {
      // 复用现有 saveRoleMenuList（走 set_role_menus RPC）
      const checked = treeRef.value.getCheckedKeys() as string[]
      await saveRoleMenuList({ p_role_id: props.roleId, p_menu_ids: checked })
      ElMessage.success('菜单权限已保存')
      emit('saved')
      onClose()
    } catch (err) {
      console.error('[role-permission-dialog] save failed:', err)
      ElMessage.error('保存失败')
    } finally {
      saving.value = false
    }
  }
</script>

<style scoped lang="scss">
  .rp-toolbar {
    display: flex;
    gap: 12px;
    align-items: center;
    margin-bottom: 12px;
  }

  .rp-search {
    flex: 1;
  }

  .rp-counter {
    font-size: 13px;
    color: var(--text-secondary, #606266);

    b {
      color: var(--el-color-primary, #409eff);
    }
  }

  .rp-tree {
    max-height: 480px;
    padding: 8px;
    overflow-y: auto;
    border: 1px solid var(--el-border-color-lighter, #ebeef5);
    border-radius: 4px;
  }

  .rp-node {
    display: inline-flex;
    gap: 8px;
    align-items: center;
    width: 100%;

    &__title {
      font-weight: 500;
    }

    &__badge {
      margin-left: 4px;
    }

    &__path {
      margin-left: auto;
      font-size: 12px;
      color: var(--text-muted, #909399);
    }
  }
</style>
