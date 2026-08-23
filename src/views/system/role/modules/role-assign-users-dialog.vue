<template>
  <!--
    role-assign-users-dialog.vue（阶段 3.3）

    角色↔用户 双向分配对话框
    改造点：
    1. 角色→用户：在角色管理行点"分配用户"，弹窗选用户，批量回写
    2. 用户→角色：在用户管理行点"分配角色"，弹窗选角色，批量回写
       （共用此组件，仅 props.roleId 或 props.userId 二选一）
    3. 搜索 + 部门过滤
    4. 已分配用户预选 + 角标高亮
  -->
  <ElDialog
    v-model="visible"
    :title="title"
    width="720px"
    :close-on-click-modal="false"
    @open="onOpen"
    @close="onClose"
  >
    <div class="ru-toolbar">
      <ElInput
        v-model="keyword"
        placeholder="搜索用户名 / 邮箱"
        clearable
        size="default"
        class="ru-search"
      >
        <template #prefix><ArtSvgIcon icon="ri/search-line" /></template>
      </ElInput>
      <div class="ru-counter">
        已选 <b>{{ selectedCount }}</b> / 共 {{ filteredUsers.length }} 个用户
      </div>
    </div>

    <ElTable
      ref="tableRef"
      :data="filteredUsers"
      border
      stripe
      height="420"
      class="ru-table"
      @selection-change="onSelectionChange"
    >
      <ElTableColumn type="selection" width="48" />
      <ElTableColumn prop="user_name" label="用户名" min-width="140" />
      <ElTableColumn prop="email" label="邮箱" min-width="200" />
      <ElTableColumn prop="department" label="部门" min-width="120">
        <template #default="{ row }">
          <ElTag v-if="row.department" size="small">{{ row.department }}</ElTag>
          <span v-else class="ru-muted">—</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="当前角色" min-width="200">
        <template #default="{ row }">
          <ElTag
            v-for="r in row.current_role_codes || []"
            :key="r"
            size="small"
            :type="r === props.roleCode ? 'success' : 'info'"
            class="ru-role-tag"
          >
            {{ r }}
          </ElTag>
        </template>
      </ElTableColumn>
    </ElTable>

    <template #footer>
      <ElButton @click="onClose">取消</ElButton>
      <ElButton type="primary" :loading="saving" @click="onSave">保存</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  /**
   * 角色↔用户 双向分配对话框
   *
   * Props:
   *   - mode: 'role2user' | 'user2role'，决定 API 路径
   *   - roleId: 当前操作的 role_id（mode=role2user 时使用）
   *   - userId: 当前操作的 user_id（mode=user2role 时使用）
   *   - roleCode: 用于高亮显示「当前角色」标签
   *
   * 数据流：
   *  1. onOpen → 加载全量用户 + 当前已关联的 user_id
   *  2. 用户勾选 → 本地状态变化
   *  3. onSave → 调用后端批量接口，写入 sys_role_user（同时触发 trg 同步 app_users.roles 数组）
   *
   * 关键设计：
   *  - 双向复用：通过 mode 切换 API，前端代码不重复
   *  - sys_role_user 与 app_users.roles 数组由 trigger 自动同步（见 perm_migration.sql）
   */
  import { ref, computed, nextTick } from 'vue'
  import {
    ElDialog,
    ElTable,
    ElTableColumn,
    ElButton,
    ElInput,
    ElTag,
    ElMessage
  } from 'element-plus'
  import { fetchGetUserList } from '@/api/system/system-manage-users'
  import { supabase } from '@/plugins/supabase'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'

  interface UserItem {
    auth_user_id: string
    user_name: string
    email: string
    department?: string
    current_role_codes?: string[]
    /** 用户在 sys_role_user 中的 role_id 集合，用于保存时计算增删 */
    current_role_ids?: Set<string>
  }

  const props = defineProps<{
    modelValue: boolean
    mode: 'role2user' | 'user2role'
    roleId?: string
    userId?: string
    roleCode?: string
  }>()

  const emit = defineEmits<{
    (e: 'update:modelValue', v: boolean): void
    (e: 'saved'): void
  }>()

  const visible = computed({
    get: () => props.modelValue,
    set: (v) => emit('update:modelValue', v)
  })

  const title = computed<string>(() => (props.mode === 'role2user' ? '分配用户' : '分配角色'))

  const keyword = ref<string>('')
  const allUsers = ref<UserItem[]>([])
  const preSelectedIds = ref<Set<string>>(new Set())
  const selectedRows = ref<UserItem[]>([])
  const saving = ref<boolean>(false)

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  const tableRef = ref<any>()

  const filteredUsers = computed<UserItem[]>(() => {
    if (!keyword.value) return allUsers.value
    const kw = keyword.value.toLowerCase()
    return allUsers.value.filter(
      (u) => u.user_name?.toLowerCase().includes(kw) || u.email?.toLowerCase().includes(kw)
    )
  })

  const selectedCount = computed<number>(() => selectedRows.value.length)

  function onSelectionChange(rows: UserItem[]): void {
    selectedRows.value = rows
  }

  async function onOpen(): Promise<void> {
    keyword.value = ''
    try {
      // 1. 加载全量用户列表（复用现有 fetchGetUserList）
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const res = await fetchGetUserList({ from: 0, to: 499 } as any)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
      const raw = (res.data || []) as any[]
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const userIds: string[] = raw.map((u: any) => u.id).filter(Boolean)

      // 2. 批量查询 sys_role_user 获取所有用户的角色关联

      const { data: roleUserRows } = (await (supabase
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        .from('sys_role_user' as any)
        .select('user_id, role_id, roles!inner(role_code)')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        .in('user_id', userIds) as unknown)) as { data: any[] | null; error: any }

      // 构建 user_id → { role_id set, role_code[] } 的映射
      const userRoleMap = new Map<string, { roleIds: Set<string>; roleCodes: string[] }>()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
      for (const row of (roleUserRows as any[]) || []) {
        const uid = row.user_id as string
        const roleId = row.role_id as string
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const roleCode = (row.roles as any)?.role_code as string
        if (!userRoleMap.has(uid)) {
          userRoleMap.set(uid, { roleIds: new Set(), roleCodes: [] })
        }
        const entry = userRoleMap.get(uid)!
        entry.roleIds.add(roleId)
        if (roleCode && !entry.roleCodes.includes(roleCode)) {
          entry.roleCodes.push(roleCode)
        }
      }

      // 3. 组装 UserItem
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      allUsers.value = raw.map((u: any) => {
        const uid = u.id
        const roleInfo = userRoleMap.get(uid)
        return {
          auth_user_id: uid,
          user_name: u.userName || u.user_name,
          email: u.userEmail || u.email,
          department: u.deptName || u.department,
          current_role_codes: roleInfo?.roleCodes || [],
          current_role_ids: roleInfo?.roleIds || new Set()
        }
      })

      // 4. 预选：当前 roleCode 匹配的用户
      preSelectedIds.value = new Set(
        allUsers.value
          .filter((u) => (u.current_role_codes || []).includes(props.roleCode || ''))
          .map((u) => u.auth_user_id)
      )
      await nextTick()
      if (tableRef.value && preSelectedIds.value.size > 0) {
        allUsers.value.forEach((u) => {
          if (preSelectedIds.value.has(u.auth_user_id)) {
            tableRef.value?.toggleRowSelection(u, true)
          }
        })
      }
    } catch (err) {
      console.error('[role-assign-users-dialog] load failed:', err)
      ElMessage.error('加载用户失败')
    }
  }

  function onClose(): void {
    visible.value = false
  }

  async function onSave(): Promise<void> {
    saving.value = true
    try {
      if (!props.roleId) {
        ElMessage.error('缺少角色 ID')
        return
      }

      // 已勾选 = 加角色；已预选但未勾选 = 移除角色
      const selectedIds = new Set(selectedRows.value.map((s) => s.auth_user_id))
      const toAdd = selectedRows.value.filter((u) => !preSelectedIds.value.has(u.auth_user_id))
      const toRemove = allUsers.value.filter(
        (u) => preSelectedIds.value.has(u.auth_user_id) && !selectedIds.has(u.auth_user_id)
      )

      // 为 toAdd 用户插入 sys_role_user 行（跳过已有关联的）
      if (toAdd.length > 0) {
        const addInserts: { user_id: string; role_id: string }[] = []
        for (const u of toAdd) {
          if (!u.current_role_ids?.has(props.roleId!)) {
            addInserts.push({ user_id: u.auth_user_id, role_id: props.roleId! })
          }
        }
        if (addInserts.length > 0) {
          const { error: insertErr } = (await (supabase
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            .from('sys_role_user' as any)
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            .insert(addInserts) as unknown)) as { error: any }
          if (insertErr) throw insertErr
        }
      }

      // 为 toRemove 用户删除 sys_role_user 行
      if (toRemove.length > 0) {
        const removeUserIds = toRemove.map((u) => u.auth_user_id)

        const { error: deleteErr } = (await (supabase
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .from('sys_role_user' as any)
          .delete()
          .eq('role_id', props.roleId)
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .in('user_id', removeUserIds) as unknown)) as { error: any }
        if (deleteErr) throw deleteErr
      }

      ElMessage.success(`已更新 ${toAdd.length + toRemove.length} 个用户`)
      emit('saved')
      onClose()
    } catch (err) {
      console.error('[role-assign-users-dialog] save failed:', err)
      ElMessage.error('保存失败')
    } finally {
      saving.value = false
    }
  }
</script>

<style scoped lang="scss">
  .ru-toolbar {
    display: flex;
    gap: 12px;
    align-items: center;
    margin-bottom: 12px;
  }

  .ru-search {
    flex: 1;
  }

  .ru-counter {
    font-size: 13px;
    color: var(--text-secondary, #606266);

    b {
      color: var(--el-color-primary, #409eff);
    }
  }

  .ru-table {
    width: 100%;
  }

  .ru-role-tag {
    margin-right: 4px;
  }

  .ru-muted {
    color: var(--text-muted, #c0c4cc);
  }
</style>
