<!-- 在线用户管理页面 -->
<template>
  <div class="art-full-height">
    <OnlineUserSearch v-model="form" @search="getData" />

    <ElCard class="flex flex-col flex-1 min-h-0 art-table-card" shadow="never">
      <ArtTableHeader v-model:columns="columnChecks" :loading="loading" @refresh="refreshData">
        <template #left>
          <ElSpace wrap></ElSpace>
        </template>
      </ArtTableHeader>

      <ArtTable
        ref="artTableRef"
        table-layout="fixed"
        row-key="id"
        :loading="loading"
        :data="data as Record<string, any>[]"
        :columns="columns"
        :pagination="pagination"
        @pagination:size-change="handleSizeChange"
        @pagination:current-change="handleCurrentChange"
      >
      </ArtTable>
    </ElCard>
  </div>
</template>

<script setup lang="tsx">
  import { useTable } from '@/composables'
  import OnlineUserSearch from './modules/online-user-search.vue'
  import { fetchOnlineUsersList, forceUserOffline, type OnlineUser } from '@/api/system/monitor'
  import ArtButtonTable from '@/components/core/forms/art-button-table/index.vue'
  import DictTag from '@/components/common/DictTag.vue'
  import { ElMessageBox, ElMessage } from 'element-plus'
  import type { TagProps } from '@/utils/element'
  import { type ColumnOption } from '@/types'
  import { formatWithDayjs } from '@/utils/time'
  import { DictType } from '@/enums/dictEnum'

  defineOptions({ name: 'MonitorOnlineUsers' })

  const artTableRef = ref()

  const form = ref({
    user_email: '',
    status: ''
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
      apiFn: (params) => handleGetOnlineUsers(params),
      immediate: true,
      apiParams: {
        current: 1,
        size: 20
      },
      columnsFactory: (): ColumnOption[] => [
        { type: 'globalIndex', width: 60, label: '序号' },
        {
          prop: 'user_email',
          label: '用户邮箱',
          minWidth: 200
        },
        {
          prop: 'user_name',
          label: '用户名',
          width: 150
        },
        {
          prop: 'ip_address',
          label: 'IP 地址',
          width: 150
        },
        {
          prop: 'status',
          label: '状态',
          width: 100,
          formatter: (row: OnlineUser) => {
            const typeMap: Record<string, TagProps['type']> = {
              online: 'success',
              offline: 'info',
              idle: 'warning'
            }
            return h(DictTag, {
              dictType: DictType.STATUS,
              // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
              value: (row as any).status === 'online' ? '1' : '0',
              typeMap
            })
          }
        },
        {
          prop: 'login_time',
          label: '登录时间',
          width: 180,
          formatter: (row: OnlineUser) => formatWithDayjs(row.login_time || row.loginTime)
        },
        {
          prop: 'last_active_time',
          label: '最后活跃',
          width: 180,
          formatter: (row: OnlineUser) =>
            formatWithDayjs(row.last_active_time || row.lastActiveTime)
        },
        {
          prop: 'user_agent',
          label: '浏览器',
          minWidth: 200,
          showOverflowTooltip: true
        },
        {
          prop: 'operation',
          label: '操作',
          width: 120,
          formatter: (row: OnlineUser) =>
            h('div', { class: 'flex gap-1' }, [
              h(ArtButtonTable, {
                type: 'delete',
                text: '强制下线',
                permission: 'monitor:online-users:forceLogout',
                onClick: () => handleForceOffline(row)
              })
            ])
        }
      ]
    }
  })

  const handleForceOffline = async (row: OnlineUser) => {
    try {
      await ElMessageBox.confirm(
        `确定要强制用户 ${row.user_name || row.userName || row.nickName || '未知'} 下线吗？`,
        '强制下线',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning'
        }
      )

      const sessionId = row.session_id || row.sessionId || ''
      const result = await forceUserOffline(sessionId)

      // 无论成功或失败，都刷新列表以显示最新状态
      await getData()

      if (!result.data) {
        console.error('强制下线失败:', result.error)
        ElMessage.error(
          (result.error as { message?: string } | null)?.message || '强制下线失败，请稍后重试'
        )
      }
    } catch (error) {
      // 用户取消操作或其他错误
      if (error !== 'cancel') {
        console.error('强制下线异常:', error)
        ElMessage.error('操作异常，请稍后重试')
      }
    }
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const handleGetOnlineUsers = async (params?: Record<string, any>) => {
    const { user_email, status } = form.value

    return await fetchOnlineUsersList({
      current: params?.current || 1,
      size: params?.size || 20,
      user_email,
      status
    })
  }
</script>

<style scoped></style>
