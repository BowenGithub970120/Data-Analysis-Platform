<!-- 定时任务管理页面 -->
<template>
  <div class="art-full-height">
    <!-- 调度器状态卡片 -->
    <div class="status-cards mb-4">
      <ElCard v-for="item in statusCards" :key="item.label" shadow="never" class="status-card">
        <div class="card-value" :style="{ color: item.color }">{{ item.value }}</div>
        <div class="card-label">{{ item.label }}</div>
      </ElCard>
    </div>

    <!-- 工具栏 + 表格 -->
    <ElCard class="flex flex-col flex-1 min-h-0 art-table-card" shadow="never">
      <ArtTableHeader :loading="loading" @refresh="fetchData">
        <template #left>
          <ElSpace wrap>
            <AuthButton type="primary" action="add" @click="handleCreate">新建任务</AuthButton>
            <AuthButton
              v-if="schedulerStatus === 'stopped'"
              type="success"
              perm="monitor:job:start-scheduler"
              :loading="schedulerLoading"
              @click="handleToggleScheduler('start')"
            >
              启动调度器
            </AuthButton>
            <AuthButton
              v-else
              type="danger"
              plain
              perm="monitor:job:stop-scheduler"
              :loading="schedulerLoading"
              @click="handleToggleScheduler('stop')"
            >
              停止调度器
            </AuthButton>
          </ElSpace>
        </template>
      </ArtTableHeader>

      <ElTable
        v-loading="loading"
        table-layout="fixed"
        :data="taskList"
        stripe
        class="flex-1 min-h-0"
        style="cursor: pointer"
        @row-click="handleRowClick"
      >
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="name" label="任务名称" min-width="140" show-overflow-tooltip />
        <ElTableColumn prop="func_name" label="函数名" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <ElTag size="small" type="info">{{ row.func_name }}</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="cron_expression" label="Cron 表达式" width="130">
          <template #default="{ row }">
            <code class="cron-code">{{ row.cron_expression }}</code>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="next_run_time" label="下次执行" width="170" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.next_run_time ? formatTime(row.next_run_time) : '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="last_run_time" label="上次执行" width="170" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.last_run_time ? formatTime(row.last_run_time) : '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="status" label="状态" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="statusTagType(row.status)" size="small">
              {{ statusText(row.status) }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <ElSpace :size="4" wrap>
              <AuthButton
                v-if="row.status === 'paused' || row.status === 'pending'"
                type="success"
                link
                size="small"
                action="start"
                @click.stop="handleControl(row, 'start')"
                >启动</AuthButton
              >
              <AuthButton
                v-if="row.status === 'running'"
                type="warning"
                link
                size="small"
                action="pause"
                @click.stop="handleControl(row, 'pause')"
                >暂停</AuthButton
              >
              <AuthButton
                v-if="row.status === 'running'"
                type="info"
                link
                size="small"
                perm="monitor:job:run"
                @click.stop="handleControl(row, 'run')"
                >立即执行</AuthButton
              >
              <AuthButton
                type="primary"
                link
                size="small"
                action="edit"
                @click.stop="handleEdit(row)"
                >编辑</AuthButton
              >
              <AuthButton
                type="danger"
                link
                size="small"
                action="delete"
                @click.stop="handleDelete(row)"
                >删除</AuthButton
              >
            </ElSpace>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <!-- 新建/编辑对话框 -->
    <TaskFormDialog
      v-model:visible="dialogVisible"
      :edit-task="currentEditTask"
      :functions="availableFunctions"
      @submit="handleFormSubmit"
    />

    <!-- 执行日志抽屉 -->
    <ElDrawer
      v-model="drawerVisible"
      :title="`${currentTask?.name || ''} - 执行日志`"
      direction="rtl"
      size="500px"
    >
      <ElTable
        v-loading="logsLoading"
        :data="taskLogs"
        stripe
        size="small"
        max-height="calc(100vh - 120px)"
      >
        <ElTableColumn prop="started_at" label="开始时间" width="170" show-overflow-tooltip>
          <template #default="{ row }">
            {{ formatTime(row.started_at) }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="finished_at" label="结束时间" width="170" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.finished_at ? formatTime(row.finished_at) : '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="duration_ms" label="耗时" width="90" align="center">
          <template #default="{ row }">
            {{ row.duration_ms != null ? `${row.duration_ms}ms` : '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="status" label="状态" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.status === 'success' ? 'success' : 'danger'" size="small">
              {{ row.status === 'success' ? '成功' : '失败' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="error_message" label="错误信息" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.error_message || '-' }}
          </template>
        </ElTableColumn>
      </ElTable>
    </ElDrawer>
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  import {
    ElCard,
    ElSpace,
    ElButton,
    ElTable,
    ElTableColumn,
    ElTag,
    ElDrawer,
    ElMessage,
    ElMessageBox
  } from 'element-plus'
  import { schedulerApi, type ScheduledTask, type TaskLog } from '@/api/system/scheduler'
  import ArtTableHeader from '@/components/core/tables/art-table-header/index.vue'
  import AuthButton from '@/components/AuthButton.vue'
  import TaskFormDialog from './modules/task-form-dialog.vue'
  import dayjs from 'dayjs'

  defineOptions({ name: 'MonitorJob' })

  // ── 数据 ──
  const loading = ref(false)
  const taskList = ref<ScheduledTask[]>([])
  const schedulerStatus = ref<'running' | 'stopped' | 'paused'>('stopped')
  const schedulerLoading = ref(false)

  const dialogVisible = ref(false)
  const currentEditTask = ref<ScheduledTask | null>(null)
  const availableFunctions = ref<Array<{ name: string; module: string; description?: string }>>([])

  const drawerVisible = ref(false)
  const currentTask = ref<ScheduledTask | null>(null)
  const taskLogs = ref<TaskLog[]>([])
  const logsLoading = ref(false)

  // ── 状态卡片 ──
  const statusCards = computed(() => [
    {
      label: '任务总数',
      value: taskList.value.length,
      color: 'var(--el-color-primary)'
    },
    {
      label: '运行中',
      value: taskList.value.filter((t) => t.status === 'running').length,
      color: 'var(--el-color-success)'
    },
    {
      label: '已暂停',
      value: taskList.value.filter((t) => t.status === 'paused').length,
      color: 'var(--el-color-warning)'
    },
    {
      label: '异常',
      value: taskList.value.filter((t) => t.status === 'error').length,
      color: 'var(--el-color-danger)'
    }
  ])

  // ── 辅助函数 ──
  const formatTime = (t: string) => dayjs(t).format('YYYY-MM-DD HH:mm:ss')

  const statusTagType = (s: string) => {
    const map: Record<string, string> = {
      running: 'success',
      paused: 'warning',
      error: 'danger',
      pending: 'info'
    }
    return (map[s] || 'info') as any
  }

  const statusText = (s: string) => {
    const map: Record<string, string> = {
      running: '运行中',
      paused: '已暂停',
      error: '异常',
      pending: '待执行'
    }
    return map[s] || s
  }

  // ── 数据加载 ──
  const fetchData = async () => {
    loading.value = true
    try {
      const res = await schedulerApi.fetchTasks()
      taskList.value = Array.isArray(res) ? res : (res as any)?.data || []
    } catch (e) {
      console.error('加载任务列表失败:', e)
      taskList.value = []
    } finally {
      loading.value = false
    }
  }

  const fetchSchedulerStatus = async () => {
    try {
      const res = await schedulerApi.fetchSchedulerStatus()
      schedulerStatus.value = res.status
    } catch (error: unknown) {
      console.error('[index->res] error:', error)
      schedulerStatus.value = 'stopped'
    }
  }

  const fetchFunctions = async () => {
    try {
      const res = await schedulerApi.fetchAvailableFunctions()
      availableFunctions.value = res.functions || []
    } catch (error: unknown) {
      console.error('[index->res] error:', error)
      availableFunctions.value = []
    }
  }

  const fetchTaskLogs = async (taskId: string) => {
    logsLoading.value = true
    try {
      const res = await schedulerApi.fetchTaskLogs(taskId, { limit: 50 })
      taskLogs.value = Array.isArray(res) ? res : []
    } catch (error: unknown) {
      console.error('[index->res] error:', error)
      taskLogs.value = []
    } finally {
      logsLoading.value = false
    }
  }

  // ── 操作 ──
  const handleCreate = () => {
    currentEditTask.value = null
    dialogVisible.value = true
  }

  const handleEdit = (row: ScheduledTask) => {
    currentEditTask.value = { ...row }
    dialogVisible.value = true
  }

  const handleRowClick = (row: ScheduledTask) => {
    currentTask.value = row
    drawerVisible.value = true
    fetchTaskLogs(row.id)
  }

  const handleFormSubmit = async (payload: Record<string, unknown>) => {
    try {
      if (currentEditTask.value) {
        await schedulerApi.updateTask(currentEditTask.value.id, payload)
        ElMessage.success('任务更新成功')
      } else {
        await schedulerApi.createTask(payload)
        ElMessage.success('任务创建成功')
      }
      dialogVisible.value = false
      await fetchData()
    } catch (e: unknown) {
      ElMessage.error(e?.detail || '操作失败')
    }
  }

  const handleDelete = async (row: ScheduledTask) => {
    try {
      await ElMessageBox.confirm(`确定要删除任务「${row.name}」吗？`, '删除确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })
      await schedulerApi.deleteTask(row.id)
      ElMessage.success('任务已删除')
      await fetchData()
    } catch (e) {
      if (e !== 'cancel') {
        ElMessage.error('删除失败')
      }
    }
  }

  const handleControl = async (row: ScheduledTask, action: 'start' | 'pause' | 'run') => {
    try {
      if (action === 'start') {
        await schedulerApi.startTask(row.id)
        ElMessage.success('任务已启动')
      } else if (action === 'pause') {
        await schedulerApi.stopTask(row.id)
        ElMessage.success('任务已暂停')
      } else if (action === 'run') {
        await schedulerApi.runTaskNow(row.id)
        ElMessage.success('任务已触发执行')
      }
      await fetchData()
    } catch (e: unknown) {
      ElMessage.error(e?.detail || '操作失败')
    }
  }

  const handleToggleScheduler = async (action: 'start' | 'stop') => {
    schedulerLoading.value = true
    try {
      if (action === 'start') {
        await schedulerApi.startScheduler()
        ElMessage.success('调度器已启动')
      } else {
        await ElMessageBox.confirm('确定要停止调度器吗？所有运行中的任务将被暂停。', '停止确认', {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning'
        })
        await schedulerApi.stopScheduler()
        ElMessage.success('调度器已停止')
      }
      await fetchSchedulerStatus()
    } catch (e: unknown) {
      if (e !== 'cancel') {
        ElMessage.error(e?.detail || '操作失败')
      }
    } finally {
      schedulerLoading.value = false
    }
  }

  // ── 初始化 ──
  onMounted(() => {
    fetchData()
    fetchSchedulerStatus()
    fetchFunctions()
  })
</script>

<style scoped>
  .status-cards {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
  }

  .status-card {
    text-align: center;
  }

  .status-card .card-value {
    font-size: 28px;
    font-weight: 500;
    line-height: 1.2;
  }

  .status-card .card-label {
    margin-top: 4px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }

  .cron-code {
    padding: 2px 6px;
    font-family: var(--font-mono, monospace);
    font-size: 12px;
    background: var(--el-fill-color-light);
    border-radius: 4px;
  }
</style>
