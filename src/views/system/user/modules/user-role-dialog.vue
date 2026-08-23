<template>
  <!--
    user-role-dialog.vue（2026-07-27 改造）

    改造点：
    1. 单选 → 多选（支持一个用户拥有多个角色）
    2. 直接操作 sys_role_user 表（与 /system/role 分配用户互通）
    3. 预选当前用户已拥有的角色
  -->
  <ElDialog
    v-model="dialog.visible"
    title="赋予角色"
    width="600px"
    align-center
    destroy-on-close
    @open="onOpen"
    @close="handleClose"
  >
    <div class="ur-toolbar">
      <ElInput
        v-model="keyword"
        placeholder="搜索角色名 / 编码"
        clearable
        size="default"
        class="ur-search"
      />
      <div class="ur-counter">
        已选 <b>{{ selectedRoles.length }}</b> / 共 {{ filteredRoles.length }} 个角色
      </div>
    </div>

    <ElTable
      ref="tableRef"
      :data="filteredRoles"
      border
      stripe
      height="360"
      @selection-change="onSelectionChange"
    >
      <ElTableColumn type="selection" width="48" />
      <ElTableColumn prop="role_name" label="角色名" min-width="140" />
      <ElTableColumn prop="role_code" label="编码" min-width="120" />
      <ElTableColumn prop="description" label="描述" min-width="160" />
    </ElTable>

    <template #footer>
      <span class="dialog-footer">
        <ElButton @click="handleClose">取 消</ElButton>
        <ElButton type="primary" :loading="dialog.loading" @click="handleSubmit">确 定</ElButton>
      </span>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { ref, computed, nextTick } from 'vue'
  import { ElDialog, ElTable, ElTableColumn, ElButton, ElInput, ElMessage } from 'element-plus'
  import { fetchGetEnableRoleList } from '@/api/system/system-manage'
  import { supabase } from '@/plugins/supabase'

  interface RoleItem {
    id: string
    role_name: string
    role_code: string
    description?: string
  }

  const emits = defineEmits(['success'])

  const dialog = ref({
    visible: false,
    loading: false
  })

  const keyword = ref<string>('')
  const allRoles = ref<RoleItem[]>([])
  const preSelectedIds = ref<Set<string>>(new Set())
  const selectedRoles = ref<RoleItem[]>([])
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const tableRef = ref<any>()
  const currentUserId = ref<string>('')

  const filteredRoles = computed<RoleItem[]>(() => {
    if (!keyword.value) return allRoles.value
    const kw = keyword.value.toLowerCase()
    return allRoles.value.filter(
      (r) => r.role_name?.toLowerCase().includes(kw) || r.role_code?.toLowerCase().includes(kw)
    )
  })

  function onSelectionChange(rows: RoleItem[]): void {
    selectedRoles.value = rows
  }

  const handleResetFields = () => {
    keyword.value = ''
    allRoles.value = []
    preSelectedIds.value = new Set()
    selectedRoles.value = []
    currentUserId.value = ''
  }

  const handleOpen = async (data: { id?: string } = {}) => {
    dialog.value.visible = true
    currentUserId.value = data.id || ''

    try {
      // 1. 加载全量角色列表
      const res = await fetchGetEnableRoleList()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
      const roles = (res.data || []) as any[]
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      allRoles.value = roles.map((r: any) => ({
        id: r.id,
        role_name: r.roleName || r.role_name,
        role_code: r.roleCode || r.role_code,
        description: r.description
      }))

      // 2. 查询当前用户已关联的角色
      if (currentUserId.value) {
        const { data: roleUserRows } = (await (supabase
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .from('sys_role_user' as any)
          .select('role_id')
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .eq('user_id', currentUserId.value) as unknown)) as { data: any[] | null; error: any }

        preSelectedIds.value = new Set((roleUserRows || []).map((r) => r.role_id))
      }

      // 3. 预选已关联的角色
      await nextTick()
      if (tableRef.value && preSelectedIds.value.size > 0) {
        allRoles.value.forEach((r) => {
          if (preSelectedIds.value.has(r.id)) {
            tableRef.value?.toggleRowSelection(r, true)
          }
        })
      }
    } catch (err) {
      console.error('[user-role-dialog] load failed:', err)
      ElMessage.error('加载角色列表失败')
    }
  }

  function onOpen(): void {
    // ElDialog @open 事件桥接，无参时使用空 id（不预选）
    handleOpen({})
  }

  const handleClose = () => {
    handleResetFields()
    dialog.value.visible = false
  }

  const handleSubmit = async () => {
    try {
      dialog.value.loading = true
      const uid = currentUserId.value
      if (!uid) {
        ElMessage.error('缺少用户 ID')
        return
      }

      const selectedIds = new Set(selectedRoles.value.map((r) => r.id))

      // 需要新增的角色
      const toAdd = selectedRoles.value.filter((r) => !preSelectedIds.value.has(r.id))
      // 需要移除的角色
      const toRemove = allRoles.value.filter(
        (r) => preSelectedIds.value.has(r.id) && !selectedIds.has(r.id)
      )

      // 插入新关联
      if (toAdd.length > 0) {
        const inserts = toAdd.map((r) => ({ user_id: uid, role_id: r.id }))
        const { error: insertErr } = (await (supabase
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .from('sys_role_user' as any)
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .insert(inserts) as unknown)) as { error: any }
        if (insertErr) throw insertErr
      }

      // 删除旧关联
      if (toRemove.length > 0) {
        const removeIds = toRemove.map((r) => r.id)
        const { error: deleteErr } = (await (supabase
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .from('sys_role_user' as any)
          .delete()
          .eq('user_id', uid)
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .in('role_id', removeIds) as unknown)) as { error: any }
        if (deleteErr) throw deleteErr
      }

      ElMessage.success(`已更新 ${toAdd.length + toRemove.length} 个角色`)
      emits('success')
      handleClose()
    } catch (err) {
      console.error('[user-role-dialog] save failed:', err)
      ElMessage.error('保存失败')
    } finally {
      dialog.value.loading = false
    }
  }

  defineExpose({
    handleOpen
  })
</script>

<style scoped lang="scss">
  .ur-toolbar {
    display: flex;
    gap: 12px;
    align-items: center;
    margin-bottom: 12px;

    .ur-search {
      width: 240px;
    }

    .ur-counter {
      font-size: 13px;
      color: var(--el-text-color-secondary);
    }
  }
</style>
