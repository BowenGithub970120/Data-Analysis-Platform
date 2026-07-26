<template>
  <ElDialog
    :model-value="visible"
    title="管理 Tab"
    width="900px"
    @update:model-value="$emit('update:visible', $event)"
  >
    <ElTable :data="tabs" style="width: 100%">
      <ElTableColumn prop="label" label="Tab 名称" width="150" />
      <ElTableColumn prop="name" label="数据键名" width="180" />
      <ElTableColumn prop="dataType" label="数据类型" width="100">
        <template #default="{ row }">
          {{ row.dataType === 'list' ? '列表' : '字典' }}
        </template>
      </ElTableColumn>
      <ElTableColumn label="列配置" min-width="200">
        <template #default="{ row }">
          <ElTag
            v-for="(col, idx) in row.columns.slice(0, 3)"
            :key="idx"
            size="small"
            style="margin-right: 5px"
          >
            {{ col.label }}({{ col.type }})
          </ElTag>
          <span v-if="row.columns.length > 3">...</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="数据量" width="100">
        <template #default="{ row }">
          <ElTag type="info">{{ row.dataCount || 0 }} 条</ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="150">
        <template #default="{ row }">
          <ElButton
            v-auth="'data:basedata:editTab'"
            type="primary"
            size="small"
            text
            @click="$emit('edit', (row as any))"
          >
            <ArtSvgIcon icon="ri:edit-line" />
            编辑
          </ElButton>
          <ElButton
            v-auth="'data:basedata:deleteTab'"
            type="danger"
            size="small"
            text
            @click="handleDelete((row as any))"
          >
            <ArtSvgIcon icon="ri:delete-bin-line" />
            删除
          </ElButton>
        </template>
      </ElTableColumn>
    </ElTable>
  </ElDialog>
</template>

<script setup lang="ts">
  import { ElMessage, ElMessageBox } from '@/utils/element'
  import { getAccessToken } from '@/services/auth/auth-service'
  import { API_PREFIX } from '@/config/app.config'

  defineOptions({ name: 'TabManageDialog' })

  import type { ColumnDef, TabConfig } from '../types'

  interface Props {
    visible: boolean
    tabs: TabConfig[]
  }

  const props = defineProps<Props>()
  const emit = defineEmits<{
    'update:visible': [value: boolean]
    edit: [tab: TabConfig]
    delete: [tab: TabConfig]
  }>()

  async function getAuthToken(): Promise<string> {
    return (await getAccessToken()) ?? ''
  }

  async function authFetch(url: string, options: Record<string, unknown> = {}): Promise<Response> {
    const token = await getAuthToken()
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    }
    return fetch(url, { ...options, headers })
  }

  const handleDelete = async (tab: TabConfig) => {
    try {
      await ElMessageBox.confirm(
        `确定要删除 "${tab.label}" 吗？这将删除该 Tab 及其所有数据！`,
        '删除确认',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'error'
        }
      )
      const response = await authFetch(`${API_PREFIX.BASE_DATA}/delete-tab`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dataKey: tab.name })
      })
      if (!response.ok) throw new Error('删除失败')
      emit('delete', tab)
      ElMessage.success('删除成功')
    } catch (error: unknown) {
      if (error !== 'cancel') {
        const message = error instanceof Error ? error.message : '删除失败'
        ElMessage.error(message)
      }
    }
  }
</script>
