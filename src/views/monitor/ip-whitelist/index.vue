<!-- IP 白名单管理页面 -->
<template>
  <div class="art-full-height">
    <IPWhitelistSearch v-model="form" @search="handleSearch" />

    <ElCard class="flex flex-col flex-1 min-h-0 art-table-card" shadow="never">
      <ArtTableHeader v-model:columns="columnChecks" :loading="loading" @refresh="refreshData">
        <template #left>
          <ElSpace wrap>
            <!-- IP 白名单总开关 -->
            <div class="flex items-center gap-2">
              <span class="text-sm text-gray-600">IP 白名单功能</span>
              <ElSwitch
                v-model="whitelistEnabled"
                :loading="switchLoading"
                @change="handleToggleWhitelist"
              />
            </div>
            <ElDivider direction="vertical" />
            <ElButton v-ripple v-auth="'monitor:ip:add'" type="primary" @click="handleAdd">
              <ElIcon><Plus /></ElIcon>
              添加 IP
            </ElButton>
          </ElSpace>
        </template>
      </ArtTableHeader>

      <ArtTable
        ref="artTableRef"
        table-layout="fixed"
        row-key="id"
        :loading="loading"
        :data="data"
        :columns="columns"
        :pagination="pagination"
        @pagination:size-change="handleSizeChange"
        @pagination:current-change="handleCurrentChange"
      >
      </ArtTable>
    </ElCard>

    <!-- 编辑对话框 -->
    <IPWhitelistDialog ref="dialogRef" @success="refreshData" />
  </div>
</template>

<script setup lang="tsx">
  import { useTable } from '@/composables'

  type SwitchValue = string | number | boolean
  import IPWhitelistSearch from './modules/ip-whitelist-search.vue'
  import IPWhitelistDialog from './modules/ip-whitelist-dialog.vue'
  import { ipWhitelistApi, type IPWhitelistItem } from '@/api/monitor/ip-whitelist'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import { ElMessageBox, ElSwitch, ElDivider } from 'element-plus'
  import { Plus } from '@element-plus/icons-vue'
  import { type ColumnOption } from '@/types'
  import { formatWithDayjs } from '@/utils/time'

  defineOptions({ name: 'MonitorIPWhitelist' })

  const artTableRef = ref()
  const dialogRef = ref()
  // IP 白名单总开关状态
  const whitelistEnabled = ref(false)
  const switchLoading = ref(false)

  // 加载开关状态
  const loadWhitelistConfig = async () => {
    whitelistEnabled.value = await ipWhitelistApi.fetchConfig().then((r) => r.enabled)
  }

  // 切换开关
  const handleToggleWhitelist = async (enabled: SwitchValue) => {
    const nextEnabled = enabled === true
    switchLoading.value = true
    try {
      await ipWhitelistApi.setConfig(nextEnabled)
      ElMessage.success(nextEnabled ? 'IP 白名单已开启' : 'IP 白名单已关闭')
    } catch (error: unknown) {
      console.error('[index->nextEnabled] error:', error)
      ElMessage.error('设置失败')
      whitelistEnabled.value = !nextEnabled // 回滚
    } finally {
      switchLoading.value = false
    }
  }

  // 页面加载时获取开关状态
  onMounted(() => {
    loadWhitelistConfig()
  })

  let form = ref({
    ip_address: '',
    enabled: undefined
  })

  const {
    data,
    columns,
    columnChecks,
    loading,
    pagination,
    getData,
    refreshData,
    handleSizeChange,
    handleCurrentChange
  } = useTable({
    core: {
      apiFn: (params) => handleGetIPWhitelist(params),
      immediate: true,
      apiParams: {
        page: 1,
        pageSize: 20
      },
      columnsFactory: (): ColumnOption[] => [
        { type: 'globalIndex', width: 60, label: '序号' },
        {
          prop: 'ip_address',
          label: 'IP 地址',
          minWidth: 150
        },
        {
          prop: 'description',
          label: '描述',
          minWidth: 200,
          showOverflowTooltip: true
        },
        {
          prop: 'enabled',
          label: '状态',
          width: 80,
          formatter: (row: IPWhitelistItem) =>
            h(ElSwitch, {
              modelValue: row.enabled,
              onChange: (val: SwitchValue) => handleToggleStatus(row, val === true)
            })
        },
        {
          prop: 'created_at',
          label: '创建时间',
          width: 180,
          formatter: (row: IPWhitelistItem) => formatWithDayjs(row.created_at)
        },
        {
          prop: 'operation',
          label: '操作',
          width: 150,
          formatter: (row: IPWhitelistItem) =>
            h('div', { class: 'flex gap-2' }, [
              h(ArtButtonTable, {
                type: 'edit',
                permission: 'monitor:ip:edit',
                text: '编辑',
                onClick: () => handleEdit(row)
              }),
              h(ArtButtonTable, {
                type: 'delete',
                permission: 'monitor:ip:delete',
                text: '删除',
                onClick: () => handleDelete(row)
              })
            ])
        }
      ]
    }
  })

  const handleSearch = () => {
    getData()
  }

  interface IPWhitelistQueryParams {
    page?: number
    pageSize?: number
  }

  const handleGetIPWhitelist = async (params?: IPWhitelistQueryParams) => {
    const { ip_address, enabled } = form.value

    return await ipWhitelistApi.fetchList({
      page: params?.page || 1,
      size: params?.pageSize || 20,
      keyword: ip_address || undefined,
      enabled: enabled !== undefined && enabled !== '' ? enabled : undefined
    })
  }

  const handleAdd = () => {
    dialogRef.value?.handleOpen()
  }

  const handleEdit = (row: IPWhitelistItem) => {
    dialogRef.value?.handleOpen(row)
  }

  const handleDelete = async (row: IPWhitelistItem) => {
    try {
      await ElMessageBox.confirm(`确定要删除 IP 地址 ${row.ip_address} 吗？`, '删除确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })
      await ipWhitelistApi.delete(row.id!)
      ElMessage.success('删除成功')
      await refreshData()
    } catch (error: unknown) {
      console.error('[index->handleDelete] error:', error)
      // 用户取消，不做任何操作
    }
  }

  const handleToggleStatus = async (row: IPWhitelistItem, enabled: boolean) => {
    try {
      await ipWhitelistApi.update(row.id!, { enabled })
      ElMessage.success(enabled ? '已启用' : '已禁用')
      await refreshData()
    } catch (error: unknown) {
      console.error('[index->handleToggleStatus] error:', error)
      ElMessage.error('状态更新失败')
    }
  }
</script>

<style scoped></style>
