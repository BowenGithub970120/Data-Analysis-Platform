<template>
  <div class="dc-preview-panel">
    <div class="dc-preview-panel__header">
      <h3 class="dc-preview-panel__title">
        <i class="ri-table-line"></i>
        数据预览
      </h3>
    </div>

    <!-- 选择器区域 -->
    <div class="dc-preview-panel__toolbar">
      <el-select
        v-model="selectedSourceId"
        placeholder="选择数据源"
        size="small"
        style="width: 160px"
        @change="onSourceChange"
      >
        <el-option
          v-for="s in sources"
          :key="s.id"
          :label="s.name"
          :value="s.id"
        />
      </el-select>

      <el-select
        v-model="selectedTable"
        placeholder="选择表"
        size="small"
        style="width: 180px"
        :disabled="!selectedSourceId"
        @change="onTableChange"
      >
        <el-option
          v-for="t in tables"
          :key="t"
          :label="t"
          :value="t"
        />
      </el-select>

      <div class="dc-preview-panel__toolbar-spacer"></div>

      <el-button
        v-if="selectedSourceId && selectedTable"
        size="small"
        text
        @click="loadPreview"
        :loading="loading"
      >
        <i class="ri-search-line"></i>
        查询
      </el-button>
    </div>

    <!-- 表格区域 -->
    <div v-if="loading" class="dc-preview-panel__loading">
      <el-icon class="is-loading"><i class="ri-loader-4-line"></i></el-icon>
      <span>加载数据…</span>
    </div>

    <div v-else-if="!previewData" class="dc-preview-panel__empty">
      <i class="ri-database-2-line"></i>
      <span>请选择数据源和表后点击查询</span>
    </div>

    <div v-else class="dc-preview-panel__table-wrap">
      <el-table
        :data="previewData.rows"
        stripe
        border
        size="small"
        max-height="400"
        style="width: 100%"
      >
        <el-table-column
          v-for="col in previewData.columns"
          :key="col.name"
          :prop="col.name"
          :label="col.name"
          :sortable="true"
          min-width="120"
        >
          <template #header>
            <div class="dc-col-header">
              <span>{{ col.name }}</span>
              <span class="dc-col-type">{{ col.type }}</span>
              <span v-if="col.nullable" class="dc-col-nullable">N</span>
            </div>
          </template>
          <template #default="{ row }">
            <span class="dc-cell-value">{{ formatCell(row[col.name]) }}</span>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页器 -->
      <div class="dc-preview-panel__pagination">
        <span class="dc-preview-panel__total">
          共 {{ previewData.total }} 条
        </span>
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[20, 50, 100]"
          :total="previewData.total"
          layout="prev, pager, next, sizes"
          small
          @change="loadPreview"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import type { DataSourceSummary, DataPreviewResponse } from '../types'
  import { useDataPreview } from '../composables/useDataPreview'

  const props = defineProps<{
    sources: DataSourceSummary[]
  }>()

  const emit = defineEmits<{
    'source-selected': [sourceId: string]
    'table-selected': [sourceId: string, tableName: string]
  }>()

  const { previewData, tables, loading, fetchTables, fetchPreview } = useDataPreview()

  const selectedSourceId = ref<string>('')
  const selectedTable = ref<string>('')
  const currentPage = ref(1)
  const pageSize = ref(50)

  /** 数据源切换 */
  async function onSourceChange(sourceId: string): Promise<void> {
    selectedTable.value = ''
    previewData.value = null
    if (!sourceId) return
    emit('source-selected', sourceId)
    await fetchTables(sourceId)
  }

  /** 表切换 */
  function onTableChange(tableName: string): void {
    if (!tableName) return
    emit('table-selected', selectedSourceId.value, tableName)
    currentPage.value = 1
    loadPreview()
  }

  /** 加载预览数据 */
  async function loadPreview(): Promise<void> {
    if (!selectedSourceId.value || !selectedTable.value) return
    await fetchPreview({
      sourceId: selectedSourceId.value,
      tableName: selectedTable.value,
      page: currentPage.value,
      pageSize: pageSize.value,
    })
  }

  /** 格式化单元格值 */
  function formatCell(value: unknown): string {
    if (value === null || value === undefined) return '—'
    if (typeof value === 'number') {
      if (Number.isInteger(value)) return value.toLocaleString()
      return value.toFixed(4)
    }
    return String(value)
  }
</script>

<style lang="scss" scoped>
  .dc-preview-panel {
    display: flex;
    flex-direction: column;
    gap: 12px;
    height: 100%;
  }

  .dc-preview-panel__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .dc-preview-panel__title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0;
    font-size: 16px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .dc-preview-panel__toolbar {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .dc-preview-panel__toolbar-spacer {
    flex: 1;
  }

  .dc-preview-panel__loading,
  .dc-preview-panel__empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 60px 20px;
    color: var(--text-secondary);
    font-size: 14px;
  }

  .dc-preview-panel__table-wrap {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 12px;
    overflow: hidden;
  }

  .dc-col-header {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .dc-col-type {
    font-size: 11px;
    font-weight: 400;
    color: var(--text-muted);
    background: var(--art-gray-200);
    padding: 1px 5px;
    border-radius: 4px;
  }

  .dc-col-nullable {
    font-size: 10px;
    font-weight: 600;
    color: var(--art-warning);
  }

  .dc-cell-value {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-size: 13px;
    font-variant-numeric: tabular-nums;
    color: var(--text-primary);
  }

  .dc-preview-panel__pagination {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 4px;
  }

  .dc-preview-panel__total {
    font-size: 13px;
    color: var(--text-secondary);
  }
</style>
