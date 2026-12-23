<template>
  <div class="data-center-page quant-page art-full-height animate-slide-up">
    <PageHeader v-bind="header" />

    <!-- 数据源统计概览 -->
    <div class="dc-stats-row">
      <div class="dc-stat-card glass-card">
        <span class="dc-stat-card__value">{{ sources.length }}</span>
        <span class="dc-stat-card__label">数据源</span>
      </div>
      <div class="dc-stat-card glass-card">
        <span class="dc-stat-card__value">{{ connectedCount }}</span>
        <span class="dc-stat-card__label">已连接</span>
      </div>
      <div class="dc-stat-card glass-card">
        <span class="dc-stat-card__value">{{ totalTableCount }}</span>
        <span class="dc-stat-card__label">数据表</span>
      </div>
      <div class="dc-stat-card glass-card">
        <span class="dc-stat-card__value">{{ disconnectedCount }}</span>
        <span class="dc-stat-card__label">未连接</span>
      </div>
    </div>

    <!-- 主内容区：三栏 Tab 切换 -->
    <div class="dc-content glass-card">
      <div class="dc-tab-bar" role="tablist">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          class="dc-tab"
          :class="{ 'is-active': activeTab === tab.key }"
          role="tab"
          :aria-selected="activeTab === tab.key"
          @click="activeTab = tab.key"
        >
          <i :class="tab.icon"></i>
          <span>{{ tab.label }}</span>
        </button>
      </div>

      <div class="dc-tab-content">
        <DataSourcePanel
          v-show="activeTab === 'sources'"
          :sources="sources"
          :loading="sourcesLoading"
          :selected-source-id="selectedSourceId"
          :syncing-id="syncingSourceId"
          @refresh="handleRefreshSources"
          @select="handleSourceSelect"
          @sync="handleSyncSource"
          @view-tables="handleViewTables"
        />

        <DataPreviewPanel
          v-show="activeTab === 'preview'"
          :sources="sources"
          @source-selected="handleSourceSelect"
          @table-selected="handleTableSelected"
        />

        <DataQualityPanel
          v-show="activeTab === 'quality'"
          :sources="sources"
          :external-source-id="selectedSourceId ?? undefined"
          :external-table-name="selectedTableName"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { quantPageHeaderProps } from '@/views/quant-analysis/page-config'
  const header = quantPageHeaderProps('dataCenter')
  import { ref, computed, onMounted } from 'vue'
  import { ElMessage } from 'element-plus'
  import PageHeader from '../components/PageHeader.vue'
  import DataSourcePanel from './components/DataSourcePanel.vue'
  import DataPreviewPanel from './components/DataPreviewPanel.vue'
  import DataQualityPanel from './components/DataQualityPanel.vue'
  import { useDataSourceConfig } from './composables/useDataSourceConfig'

  defineOptions({ name: 'QuantDataCenter' })

  const { sources, loading: sourcesLoading, fetchSources, syncSource } = useDataSourceConfig()

  const activeTab = ref<'sources' | 'preview' | 'quality'>('sources')
  const selectedSourceId = ref<string | null>(null)
  const selectedTableName = ref<string>('')
  const syncingSourceId = ref<string | null>(null)

  /** Tab 定义 */
  const tabs = [
    { key: 'sources' as const, label: '数据源配置', icon: 'ri-database-2-line' },
    { key: 'preview' as const, label: '数据预览', icon: 'ri-table-line' },
    { key: 'quality' as const, label: '数据质量', icon: 'ri-shield-check-line' }
  ]

  /** 已连接数据源数量 */
  const connectedCount = computed(
    () => sources.value.filter((s) => s.status === 'connected').length
  )

  /** 未连接数据源数量 */
  const disconnectedCount = computed(
    () => sources.value.filter((s) => s.status === 'disconnected' || s.status === 'error').length
  )

  /** 总数据表数量 */
  const totalTableCount = computed(() => sources.value.reduce((sum, s) => sum + s.tableCount, 0))

  /** 刷新数据源列表 */
  async function handleRefreshSources(): Promise<void> {
    await fetchSources()
  }

  /** 选中数据源 */
  function handleSourceSelect(sourceId: string): void {
    selectedSourceId.value = sourceId
  }

  /** 触发同步（等待后台任务结束后反馈真实结果） */
  async function handleSyncSource(sourceId: string): Promise<void> {
    syncingSourceId.value = sourceId
    try {
      const { outcome } = await syncSource(sourceId)
      if (outcome === 'completed') {
        ElMessage.success('同步完成，数据源元数据已更新')
      } else if (outcome === 'failed') {
        ElMessage.error('同步失败，请查看后端同步任务错误信息')
      } else {
        ElMessage.warning('同步仍在后台进行中，稍后刷新查看结果')
      }
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : '同步失败'
      ElMessage.error(message)
    } finally {
      syncingSourceId.value = null
    }
  }

  /** 查看表 → 切换到数据预览 Tab */
  function handleViewTables(sourceId: string): void {
    selectedSourceId.value = sourceId
    activeTab.value = 'preview'
  }

  /** 表被选中 → 记录表名，供「数据质量」Tab 联动 */
  function handleTableSelected(sourceId: string, tableName: string): void {
    selectedSourceId.value = sourceId
    selectedTableName.value = tableName
  }

  onMounted(() => {
    fetchSources()
  })
</script>

<style lang="scss" scoped>
  @use '../quant-common';

  .data-center-page {
    display: flex;
    flex-direction: column;
    gap: 20px;
    max-width: 1440px;
    padding: 20px;
    margin: 0 auto;
  }

  /* ── 统计卡片行 ── */
  .dc-stats-row {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
  }

  .dc-stat-card {
    display: flex;
    flex-direction: column;
    gap: 4px;
    align-items: center;
    padding: 16px 12px;
    text-align: center;
  }

  .dc-stat-card__value {
    font-family: Bahnschrift, 'Segoe UI Variable Display', sans-serif;
    font-size: 28px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
    color: var(--art-primary);
  }

  .dc-stat-card__label {
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
  }

  /* ── 主内容区 ── */
  .dc-content {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-height: 0;
    padding: 0;
    overflow: hidden;
  }

  /* Tab 切换栏 */
  .dc-tab-bar {
    display: flex;
    flex-shrink: 0;
    gap: 0;
    padding: 0 16px;
    border-bottom: 1px solid var(--art-card-border);
  }

  .dc-tab {
    display: flex;
    gap: 8px;
    align-items: center;
    height: 44px;
    padding: 0 20px;
    font-size: 14px;
    font-weight: 500;
    color: var(--text-secondary);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    transition: all 150ms ease;

    &:hover {
      color: var(--text-primary);
      background: var(--art-hover-color);
    }

    &.is-active {
      font-weight: 600;
      color: var(--art-primary);
      border-bottom-color: var(--art-primary);
    }
  }

  .dc-tab-content {
    flex: 1;
    min-height: 0;
    padding: 20px;
    overflow-y: auto;
  }
</style>
