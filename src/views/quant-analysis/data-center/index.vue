<template>
  <div class="data-center-page quant-page art-full-height animate-slide-up">
    <PageHeader
      eyebrow="Data Center"
      title="数据中心"
      title-icon="ri-database-2-line"
      description="集中管理量化数据源，预览数据表内容，监控数据质量指标。"
    />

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
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted } from 'vue'
  import PageHeader from '../components/PageHeader.vue'
  import DataSourcePanel from './components/DataSourcePanel.vue'
  import DataPreviewPanel from './components/DataPreviewPanel.vue'
  import DataQualityPanel from './components/DataQualityPanel.vue'
  import { useDataSourceConfig } from './composables/useDataSourceConfig'

  defineOptions({ name: 'QuantDataCenter' })

  const { sources, loading: sourcesLoading, fetchSources, syncSource } = useDataSourceConfig()

  const activeTab = ref<'sources' | 'preview' | 'quality'>('sources')
  const selectedSourceId = ref<string | null>(null)
  const syncingSourceId = ref<string | null>(null)

  /** Tab 定义 */
  const tabs = [
    { key: 'sources' as const, label: '数据源配置', icon: 'ri-database-2-line' },
    { key: 'preview' as const, label: '数据预览', icon: 'ri-table-line' },
    { key: 'quality' as const, label: '数据质量', icon: 'ri-shield-check-line' },
  ]

  /** 已连接数据源数量 */
  const connectedCount = computed(() =>
    sources.value.filter((s) => s.status === 'connected').length
  )

  /** 未连接数据源数量 */
  const disconnectedCount = computed(() =>
    sources.value.filter((s) => s.status === 'disconnected' || s.status === 'error').length
  )

  /** 总数据表数量 */
  const totalTableCount = computed(() =>
    sources.value.reduce((sum, s) => sum + s.tableCount, 0)
  )

  /** 刷新数据源列表 */
  async function handleRefreshSources(): Promise<void> {
    await fetchSources()
  }

  /** 选中数据源 */
  function handleSourceSelect(sourceId: string): void {
    selectedSourceId.value = sourceId
  }

  /** 触发同步 */
  async function handleSyncSource(sourceId: string): Promise<void> {
    syncingSourceId.value = sourceId
    try {
      await syncSource(sourceId)
      ElMessage.success('同步任务已提交')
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

  /** 表被选中 → 切换到数据质量 Tab */
  function handleTableSelected(sourceId: string, _tableName: string): void {
    selectedSourceId.value = sourceId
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
    padding: 20px;
    max-width: 1440px;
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
    align-items: center;
    gap: 4px;
    padding: 16px 12px;
    text-align: center;
  }

  .dc-stat-card__value {
    font-family: 'Bahnschrift', 'Segoe UI Variable Display', sans-serif;
    font-size: 28px;
    font-weight: 800;
    color: var(--art-primary);
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
  }

  .dc-stat-card__label {
    font-size: 13px;
    color: var(--text-secondary);
    font-weight: 500;
  }

  /* ── 主内容区 ── */
  .dc-content {
    display: flex;
    flex-direction: column;
    flex: 1;
    min-height: 0;
    padding: 0;
    overflow: hidden;
  }

  /* Tab 切换栏 */
  .dc-tab-bar {
    display: flex;
    gap: 0;
    border-bottom: 1px solid var(--art-card-border);
    padding: 0 16px;
    flex-shrink: 0;
  }

  .dc-tab {
    display: flex;
    align-items: center;
    gap: 8px;
    height: 44px;
    padding: 0 20px;
    border: none;
    border-bottom: 2px solid transparent;
    background: transparent;
    font-size: 14px;
    font-weight: 500;
    color: var(--text-secondary);
    cursor: pointer;
    transition: all 150ms ease;
    white-space: nowrap;

    &:hover {
      color: var(--text-primary);
      background: var(--art-hover-color);
    }

    &.is-active {
      color: var(--art-primary);
      border-bottom-color: var(--art-primary);
      font-weight: 600;
    }
  }

  .dc-tab-content {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    padding: 20px;
  }
</style>
