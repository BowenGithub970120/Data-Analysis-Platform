<!-- 缓存监控页面 -->
<template>
  <div class="art-full-height">
    <!-- 统计卡片 -->
    <div class="stats-grid">
      <ElCard shadow="never" class="stat-card">
        <div class="stat-row">
          <span class="stat-label">缓存 Key 总数</span>
          <span class="stat-value">{{ totalKeys }}</span>
        </div>
      </ElCard>
      <ElCard shadow="never" class="stat-card">
        <div class="stat-row">
          <span class="stat-label">L1 命中率</span>
          <span class="stat-value">{{ stats?.l1?.hit_rate ?? 0 }}%</span>
        </div>
      </ElCard>
      <ElCard shadow="never" class="stat-card">
        <div class="stat-row">
          <span class="stat-label">L1 条目</span>
          <span class="stat-value"
            >{{ stats?.l1?.size ?? 0 }} / {{ stats?.l1?.max_size ?? 0 }}</span
          >
        </div>
      </ElCard>
      <ElCard shadow="never" class="stat-card">
        <div class="stat-row">
          <span class="stat-label">Redis (L2)</span>
          <span
            class="stat-value"
            :style="{
              color: stats?.l2?.available ? 'var(--color-text-success)' : 'var(--color-text-danger)'
            }"
          >
            {{ stats?.l2?.available ? '已连接' : '未连接' }}
          </span>
        </div>
      </ElCard>
    </div>

    <!-- 搜索栏 -->
    <div class="search-bar">
      <ElSpace wrap>
        <ElInput
          v-model="namespaceFilter"
          placeholder="命名空间过滤"
          clearable
          style="width: 240px"
          @keyup.enter="handleSearch"
        />
        <ElButton type="primary" :loading="loading" @click="handleSearch"> 搜索 </ElButton>
        <ElButton @click="handleReset">重置</ElButton>
      </ElSpace>

      <ElSpace wrap>
        <AuthButton
          type="danger"
          plain
          perm="monitor:cache:clear-namespace"
          :disabled="!namespaceFilter"
          @click="handleClearNamespace"
        >
          清除命名空间
        </AuthButton>
        <AuthButton
          type="danger"
          perm="monitor:cache:clear-all"
          :loading="clearing"
          @click="handleClearAll"
        >
          清空全部缓存
        </AuthButton>
        <ElButton :loading="loading" @click="refreshData">
          <ElIcon><Refresh /></ElIcon>
        </ElButton>
      </ElSpace>
    </div>

    <!-- Key 列表 -->
    <ElCard class="flex flex-col flex-1 min-h-0 art-table-card" shadow="never">
      <ArtTableHeader v-model:columns="columnChecks" :loading="loading" @refresh="refreshData">
        <template #left>
          <ElSpace wrap></ElSpace>
        </template>
      </ArtTableHeader>

      <ArtTable
        ref="tableRef"
        table-layout="fixed"
        row-key="key"
        :loading="loading"
        :data="tableData as Record<string, any>[]"
        :columns="columns"
        :pagination="pagination"
        @pagination:size-change="handleSizeChange"
        @pagination:current-change="handleCurrentChange"
      />
    </ElCard>

    <!-- 查看值对话框 -->
    <ElDialog v-model="valueDialogVisible" title="缓存值详情" width="700px" destroy-on-close>
      <div class="value-display">
        <div class="value-meta">
          <ElTag type="info">{{ currentKey?.type }}</ElTag>
          <span class="value-key">{{ currentKey?.key }}</span>
        </div>
        <ElDivider />
        <pre class="value-content">{{ formattedValue }}</pre>
      </div>
    </ElDialog>
  </div>
</template>

<script setup lang="tsx">
  import { ElMessageBox, ElTag, ElMessage } from 'element-plus'
  import { Refresh } from '@element-plus/icons-vue'
  import AuthButton from '@/components/AuthButton.vue'
  import type { ColumnOption } from '@/types'
  import cacheApi, { type CacheStats, type CacheKeyItem } from '@/api/monitor/cache'

  defineOptions({ name: 'MonitorCache' })

  // 统计
  const stats = ref<CacheStats | null>(null)
  const totalKeys = ref(0)
  const namespaceFilter = ref('')

  // 列表
  const loading = ref(false)
  const clearing = ref(false)
  const tableData = ref<CacheKeyItem[]>([])
  const currentPage = ref(1)
  const pageSize = ref(50)

  const pagination = reactive({
    current: 1,
    size: 50,
    total: 0
  })

  const columns = ref<ColumnOption[]>([
    { type: 'globalIndex', width: 60, label: '序号' },
    { prop: 'key', label: 'Key', minWidth: 300, showOverflowTooltip: true },
    {
      prop: 'type',
      label: '类型',
      width: 120,
      formatter: (row: CacheKeyItem) =>
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        h(ElTag as any, { type: getTypeColor(row.type) as string, size: 'small' }, () => row.type)
    },
    {
      prop: 'size',
      label: '大小',
      width: 100,
      formatter: (row: CacheKeyItem) => formatSize(row.size)
    },
    {
      prop: 'operation',
      label: '操作',
      width: 160,
      formatter: (row: CacheKeyItem) =>
        h('div', { class: 'flex gap-1' }, [
          h(
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            ElTag as any,
            {
              type: 'primary',
              class: 'cursor-pointer',
              onClick: () => handleViewValue(row)
            },
            () => '查看值'
          ),
          h(
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            ElTag as any,
            {
              type: 'danger',
              class: 'cursor-pointer',
              onClick: () => handleDeleteKey(row)
            },
            () => '删除'
          )
        ])
    }
  ])

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const columnChecks = ref<any[]>(columns.value.map((c) => c.prop || c.type || ''))

  function getTypeColor(type: string): 'success' | 'warning' | 'info' | '' {
    const map: Record<string, 'success' | 'warning' | 'info' | ''> = {
      dict: 'success',
      list: 'warning',
      str: 'info',
      int: '',
      float: ''
    }
    return map[type] || ''
  }

  function formatSize(bytes: number) {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }

  // 查看值
  const valueDialogVisible = ref(false)
  const currentKey = ref<CacheKeyItem | null>(null)
  const formattedValue = computed(() => {
    if (!currentKey.value) return ''
    try {
      const v = currentKey.value.value
      return typeof v === 'object' ? JSON.stringify(v, null, 2) : String(v)
    } catch (error: unknown) {
      console.error('[index->v] error:', error)
      return String(currentKey.value.value)
    }
  })

  function handleViewValue(row: CacheKeyItem) {
    currentKey.value = row
    valueDialogVisible.value = true
  }

  // 加载数据 — parseResponse 已解包 data 字段，返回的是内层数据
  async function loadStats() {
    try {
      stats.value = await cacheApi.fetchStats()
    } catch (error: unknown) {
      console.error('[index->loadStats] error:', error)
      // 静默失败
    }
  }

  async function loadKeys() {
    loading.value = true
    try {
      const d = await cacheApi.fetchKeys({
        namespace: namespaceFilter.value || undefined,
        page: currentPage.value,
        page_size: pageSize.value
      })
      tableData.value = d.items
      totalKeys.value = d.total
      pagination.total = d.total
      pagination.current = d.page
      pagination.size = d.page_size
    } catch (error: unknown) {
      console.error('[index->d] error:', error)
      tableData.value = []
      totalKeys.value = 0
      pagination.total = 0
    } finally {
      loading.value = false
    }
  }

  async function refreshData() {
    await Promise.all([loadStats(), loadKeys()])
  }

  function handleSearch() {
    currentPage.value = 1
    loadKeys()
  }

  function handleReset() {
    namespaceFilter.value = ''
    currentPage.value = 1
    loadKeys()
  }

  function handleSizeChange(size: number) {
    pageSize.value = size
    currentPage.value = 1
    loadKeys()
  }

  function handleCurrentChange(page: number) {
    currentPage.value = page
    loadKeys()
  }

  // 清除操作
  async function handleDeleteKey(row: CacheKeyItem) {
    try {
      await ElMessageBox.confirm(`确定要删除 key "${row.key}" 吗？`, '删除确认', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })
      await cacheApi.deleteKey(row.key)
      ElMessage.success('已删除')
      await loadKeys()
    } catch (e) {
      if (e !== 'cancel') ElMessage.error('删除失败')
    }
  }

  async function handleClearNamespace() {
    const ns = namespaceFilter.value
    if (!ns) return
    try {
      await ElMessageBox.confirm(
        `确定要清除命名空间 "${ns}" 下的所有缓存 key 吗？此操作不可恢复。`,
        '清除命名空间',
        { confirmButtonText: '确定清除', cancelButtonText: '取消', type: 'warning' }
      )
      clearing.value = true
      await cacheApi.deleteNamespace(ns)
      ElMessage.success(`命名空间 "${ns}" 已清除`)
      await loadKeys()
    } catch (e) {
      if (e !== 'cancel') ElMessage.error('清除失败')
    } finally {
      clearing.value = false
    }
  }

  async function handleClearAll() {
    try {
      await ElMessageBox.confirm('确定要清空全部缓存吗？此操作不可恢复。', '清空全部缓存', {
        confirmButtonText: '确定清空',
        cancelButtonText: '取消',
        type: 'warning'
      })
      clearing.value = true
      await cacheApi.clearAll()
      ElMessage.success('全部缓存已清空')
      await refreshData()
    } catch (e) {
      if (e !== 'cancel') ElMessage.error('清空失败')
    } finally {
      clearing.value = false
    }
  }

  // 初始化
  onMounted(() => {
    refreshData()
  })
</script>

<style scoped>
  .stats-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
    margin-bottom: 16px;
  }

  .stat-card {
    border-radius: var(--border-radius-lg);
  }

  .stat-card :deep(.el-card__body) {
    padding: 16px;
  }

  .stat-row {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .stat-label {
    font-size: 13px;
    color: var(--color-text-secondary);
  }

  .stat-value {
    font-size: 24px;
    font-weight: 500;
    color: var(--color-text-primary);
  }

  .search-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;
  }

  .value-display {
    .value-meta {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-bottom: 12px;

      .value-key {
        font-family: var(--font-mono);
        font-size: 13px;
        color: var(--color-text-secondary);
      }
    }

    .value-content {
      max-height: 400px;
      padding: 12px 16px;
      margin: 0;
      overflow: auto;
      font-family: var(--font-mono);
      font-size: 12px;
      line-height: 1.6;
      word-break: break-all;
      white-space: pre-wrap;
      background: var(--color-background-secondary);
      border-radius: var(--border-radius-md);
    }
  }

  .cursor-pointer {
    cursor: pointer;
  }
</style>
