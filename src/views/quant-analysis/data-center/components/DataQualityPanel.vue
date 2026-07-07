<template>
  <div class="dc-quality-panel">
    <div class="dc-quality-panel__header">
      <h3 class="dc-quality-panel__title">
        <i class="ri-shield-check-line"></i>
        数据质量
      </h3>
    </div>

    <!-- 选择器区域 -->
    <div class="dc-quality-panel__toolbar">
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

      <el-button
        v-if="selectedSourceId && selectedTable"
        size="small"
        text
        type="primary"
        :loading="loading"
        @click="loadQuality"
      >
        <i class="ri-search-line"></i>
        检查
      </el-button>
    </div>

    <div v-if="loading" class="dc-quality-panel__loading">
      <el-icon class="is-loading"><i class="ri-loader-4-line"></i></el-icon>
      <span>检查数据质量…</span>
    </div>

    <div v-else-if="!report" class="dc-quality-panel__empty">
      <i class="ri-shield-check-line"></i>
      <span>请选择数据源和表后点击检查</span>
    </div>

    <!-- 质量报告内容 -->
    <div v-else class="dc-quality-panel__report">
      <!-- 综合评分 -->
      <div class="dc-quality-score" :class="scoreClass">
        <div class="dc-quality-score__value">{{ report.overallScore }}</div>
        <div class="dc-quality-score__label">综合评分</div>
      </div>

      <!-- 完整性 -->
      <div class="dc-quality-row">
        <span class="dc-quality-row__label">数据完整性</span>
        <el-progress
          :percentage="report.completeness"
          :color="completenessColor"
          :stroke-width="8"
        />
      </div>

      <!-- 时效性 -->
      <div class="dc-quality-row">
        <span class="dc-quality-row__label">数据时效性</span>
        <div class="dc-quality-row__value">
          <span>最后更新：{{ formatTime(report.freshness.lastUpdate) }}</span>
          <span class="dc-quality-staleness">
            {{ formatStaleness(report.freshness.stalenessMinutes) }}
          </span>
        </div>
      </div>

      <!-- 重复行 -->
      <div class="dc-quality-row">
        <span class="dc-quality-row__label">重复行数</span>
        <span class="dc-quality-row__value" :class="{ 'is-warning': report.duplicateRows > 0 }">
          {{ report.duplicateRows > 0 ? `${report.duplicateRows} 行` : '无重复' }}
        </span>
      </div>

      <!-- 空值列 -->
      <div v-if="report.nullColumns.length > 0" class="dc-quality-section">
        <h4 class="dc-quality-section__title">空值列</h4>
        <el-table :data="report.nullColumns" size="small" max-height="180">
          <el-table-column prop="column" label="列名" min-width="100" />
          <el-table-column prop="nullCount" label="空值数" width="100" sortable />
          <el-table-column prop="nullRatio" label="空值率" width="100" sortable>
            <template #default="{ row }">
              <span :style="{ color: row.nullRatio > 0.1 ? 'var(--art-error)' : 'var(--art-warning)' }">
                {{ (row.nullRatio * 100).toFixed(2) }}%
              </span>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 异常值列 -->
      <div v-if="report.outlierColumns.length > 0" class="dc-quality-section">
        <h4 class="dc-quality-section__title">异常值列</h4>
        <el-table :data="report.outlierColumns" size="small" max-height="180">
          <el-table-column prop="column" label="列名" min-width="100" />
          <el-table-column prop="outlierCount" label="异常值数" width="120" sortable />
        </el-table>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { DataSourceSummary, DataQualityReport } from '../types'
  import { useDataQuality } from '../composables/useDataQuality'
  import { useDataPreview } from '../composables/useDataPreview'

  const props = defineProps<{
    sources: DataSourceSummary[]
  }>()

  const { qualityReport: report, loading, fetchQuality } = useDataQuality()
  const { tables, fetchTables } = useDataPreview()

  const selectedSourceId = ref<string>('')
  const selectedTable = ref<string>('')

  /** 综合评分颜色等级 */
  const scoreClass = computed(() => {
    if (!report.value) return ''
    const score = report.value.overallScore
    if (score >= 80) return 'is-good'
    if (score >= 60) return 'is-warning'
    return 'is-bad'
  })

  /** 完整性进度条颜色 */
  const completenessColor = computed(() => {
    if (!report.value) return 'var(--art-success)'
    const c = report.value.completeness
    if (c >= 95) return 'var(--art-success)'
    if (c >= 80) return 'var(--art-warning)'
    return 'var(--art-error)'
  })

  /** 数据源切换 */
  async function onSourceChange(sourceId: string): Promise<void> {
    selectedTable.value = ''
    report.value = null
    if (!sourceId) return
    await fetchTables(sourceId)
  }

  /** 表切换 */
  function onTableChange(_tableName: string): void {
    report.value = null
  }

  /** 加载质量报告 */
  async function loadQuality(): Promise<void> {
    if (!selectedSourceId.value || !selectedTable.value) return
    await fetchQuality(selectedSourceId.value, selectedTable.value)
  }

  /** 格式化时间 */
  function formatTime(iso: string): string {
    try {
      const date = new Date(iso)
      const pad = (n: number) => String(n).padStart(2, '0')
      return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
    } catch {
      return iso
    }
  }

  /** 格式化时效性 */
  function formatStaleness(minutes: number): string {
    if (minutes < 60) return `${minutes} 分钟前`
    if (minutes < 1440) return `${Math.floor(minutes / 60)} 小时前`
    return `${Math.floor(minutes / 1440)} 天前`
  }
</script>

<style lang="scss" scoped>
  .dc-quality-panel {
    display: flex;
    flex-direction: column;
    gap: 12px;
    height: 100%;
  }

  .dc-quality-panel__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .dc-quality-panel__title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0;
    font-size: 16px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .dc-quality-panel__toolbar {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .dc-quality-panel__loading,
  .dc-quality-panel__empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 60px 20px;
    color: var(--text-secondary);
    font-size: 14px;
  }

  .dc-quality-panel__report {
    display: flex;
    flex-direction: column;
    gap: 14px;
    overflow-y: auto;
    flex: 1;
  }

  /* 综合评分 */
  .dc-quality-score {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 20px;
    border-radius: var(--radius-lg, 12px);
    background: var(--default-box-color);
    border: 1px solid var(--art-card-border);

    &.is-good {
      border-color: var(--art-success);
    }

    &.is-warning {
      border-color: var(--art-warning);
    }

    &.is-bad {
      border-color: var(--art-error);
    }
  }

  .dc-quality-score__value {
    font-family: 'Bahnschrift', 'Segoe UI Variable Display', sans-serif;
    font-size: 48px;
    font-weight: 800;
    line-height: 1.1;
    font-variant-numeric: tabular-nums;

    .is-good & {
      color: var(--art-success);
    }

    .is-warning & {
      color: var(--art-warning);
    }

    .is-bad & {
      color: var(--art-error);
    }
  }

  .dc-quality-score__label {
    font-size: 13px;
    color: var(--text-secondary);
    margin-top: 4px;
  }

  /* 指标行 */
  .dc-quality-row {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .dc-quality-row__label {
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
  }

  .dc-quality-row__value {
    font-size: 14px;
    color: var(--text-primary);
    display: flex;
    flex-direction: column;
    gap: 2px;

    &.is-warning {
      color: var(--art-warning);
    }
  }

  .dc-quality-staleness {
    font-size: 12px;
    color: var(--text-muted);
  }

  /* 子表格区域 */
  .dc-quality-section {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .dc-quality-section__title {
    margin: 0;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary);
  }
</style>
