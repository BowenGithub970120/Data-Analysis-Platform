<template>
  <div class="msc-page">
    <!-- 顶部统计条 -->
    <div class="msc-stats">
      <div class="msc-stat-card">
        <span class="msc-stat-card__label">总源数</span>
        <span class="msc-stat-card__value">{{ stats.total }}</span>
      </div>
      <div class="msc-stat-card msc-stat-card--success">
        <span class="msc-stat-card__label">正常</span>
        <span class="msc-stat-card__value">{{ stats.normal }}</span>
      </div>
      <div class="msc-stat-card msc-stat-card--danger">
        <span class="msc-stat-card__label">异常</span>
        <span class="msc-stat-card__value">{{ stats.error }}</span>
      </div>
      <div class="msc-stat-card msc-stat-card--warning">
        <span class="msc-stat-card__label">停更</span>
        <span class="msc-stat-card__value">{{ stats.stale }}</span>
      </div>
      <div class="msc-stat-card">
        <span class="msc-stat-card__label">总记录数</span>
        <span class="msc-stat-card__value">{{ formatNumber(stats.totalRows) }}</span>
      </div>
    </div>

    <!-- 筛选条 -->
    <div class="msc-filters">
      <el-select
        v-model="statusFilter"
        class="msc-filter-select"
        clearable
        placeholder="按状态筛选"
        size="default"
      >
        <el-option label="正常" value="normal" />
        <el-option label="异常" value="error" />
        <el-option label="停更" value="stale" />
        <el-option label="采集中" value="running" />
      </el-select>
      <el-select
        v-model="countryFilter"
        class="msc-filter-select"
        clearable
        placeholder="按国家/地区筛选"
        size="default"
      >
        <el-option v-for="c in countryOptions" :key="c" :label="c" :value="c" />
      </el-select>
      <el-button :loading="loading" :icon="Refresh" size="default" @click="loadAll">
        刷新
      </el-button>
    </div>

    <!-- 主对比表 -->
    <el-table v-loading="loading" :data="filteredRows" border class="msc-table" size="default">
      <el-table-column label="数据源" min-width="150" prop="source" show-overflow-tooltip>
        <template #default="{ row }">
          <span class="msc-source-name">{{ row.source }}</span>
        </template>
      </el-table-column>
      <el-table-column label="国家/地区" min-width="110" prop="country" />
      <el-table-column label="状态" min-width="90">
        <template #default="{ row }">
          <el-tag :type="row.state.type" effect="dark" size="small">{{ row.state.label }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="健康度" min-width="95">
        <template #default="{ row }">
          <el-tag
            v-if="row.health"
            :type="healthTagType(row.health.status)"
            effect="plain"
            size="small"
          >
            {{ healthLabel(row.health.status) }}
          </el-tag>
          <span v-else class="msc-muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="最近更新" min-width="160">
        <template #default="{ row }">
          <span v-if="row.lastFetched">{{ formatTime(row.lastFetched) }}</span>
          <span v-else class="msc-muted">从未采集</span>
        </template>
      </el-table-column>
      <el-table-column align="right" label="表数量" min-width="90" prop="tableCount" />
      <el-table-column align="right" label="记录数" min-width="110">
        <template #default="{ row }">{{ formatNumber(row.totalRows) }}</template>
      </el-table-column>
      <el-table-column label="7 天成功率" min-width="100">
        <template #default="{ row }">
          <span v-if="row.health && row.health.recent_success_rate != null">
            {{ (row.health.recent_success_rate * 100).toFixed(0) }}%
          </span>
          <span v-else class="msc-muted">—</span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'CattleGlobalSourceComparison' })

  import { computed, onMounted, ref } from 'vue'
  import dayjs from 'dayjs'
  import { Refresh } from '@element-plus/icons-vue'
  import { ElMessage } from 'element-plus'
  import { fetchCGDDDSources } from '@/api/system/cattle-global-ddd'
  import type { CGDDDSourceStatus } from '@/types/cattle-global'
  import {
    fetchSourcesHealth,
    fetchSourcesStats,
    type SourceHealthItem,
    type SourceStats
  } from './api'

  /** 停更判定阈值：最近更新时间早于该天数视为停更 */
  const STALE_DAYS = 14

  interface RowState {
    label: string
    type: 'success' | 'danger' | 'warning' | 'primary' | 'info'
  }

  interface CompareRow {
    source: string
    country: string
    status: string
    lastFetched: string | null
    tableCount: number
    totalRows: number
    state: RowState
    health: SourceHealthItem | null
  }

  const loading = ref(false)
  const rows = ref<CompareRow[]>([])
  const healthMap = ref<Map<string, SourceHealthItem>>(new Map())
  const statsApi = ref<SourceStats | null>(null)

  const statusFilter = ref<string>('')
  const countryFilter = ref<string>('')

  const countryOptions = computed(() => {
    const set = new Set(rows.value.map((r) => r.country).filter(Boolean))
    return [...set].sort()
  })

  /** 依据 /sources 的 status + lastFetched 推导展示状态（红=异常/停更，绿=正常） */
  function deriveState(item: CGDDDSourceStatus): RowState {
    if (item.status === 'error') return { label: '异常', type: 'danger' }
    if (item.status === 'running') return { label: '采集中', type: 'primary' }
    const stale = !item.lastFetched || dayjs().diff(dayjs(item.lastFetched), 'day') > STALE_DAYS
    if (stale) return { label: '停更', type: 'danger' }
    return { label: '正常', type: 'success' }
  }

  function buildRows(
    sources: CGDDDSourceStatus[],
    health: Map<string, SourceHealthItem>
  ): CompareRow[] {
    return sources.map((item) => ({
      source: item.source,
      country: item.country,
      status: item.status,
      lastFetched: item.lastFetched,
      tableCount: item.tableCount,
      totalRows: item.totalRows,
      state: deriveState(item),
      health: health.get(item.source) ?? null
    }))
  }

  const filteredRows = computed(() =>
    rows.value.filter((r) => {
      if (statusFilter.value && r.state.label !== statusFilterLabel(statusFilter.value)) {
        return false
      }
      if (countryFilter.value && r.country !== countryFilter.value) return false
      return true
    })
  )

  function statusFilterLabel(v: string): string {
    const map: Record<string, string> = {
      normal: '正常',
      error: '异常',
      stale: '停更',
      running: '采集中'
    }
    return map[v] ?? v
  }

  const stats = computed(() => {
    const normal = rows.value.filter((r) => r.state.label === '正常').length
    const error = rows.value.filter((r) => r.state.label === '异常').length
    const stale = rows.value.filter((r) => r.state.label === '停更').length
    return {
      total: rows.value.length,
      normal,
      error,
      stale,
      totalRows: statsApi.value?.totalRows ?? rows.value.reduce((s, r) => s + r.totalRows, 0)
    }
  })

  function formatTime(v: string): string {
    return dayjs(v).format('YYYY-MM-DD HH:mm')
  }

  function formatNumber(n: number): string {
    return n.toLocaleString('zh-CN')
  }

  function healthTagType(status: string): 'success' | 'warning' | 'danger' | 'info' {
    if (status === 'healthy') return 'success'
    if (status === 'degraded') return 'warning'
    if (status === 'failed') return 'danger'
    return 'info'
  }

  function healthLabel(status: string): string {
    const map: Record<string, string> = {
      healthy: '健康',
      degraded: '降级',
      failed: '失败',
      unknown: '未知'
    }
    return map[status] ?? status
  }

  async function loadAll(): Promise<void> {
    loading.value = true
    try {
      const [sourcesRes, health, statsRes] = await Promise.all([
        fetchCGDDDSources(),
        fetchSourcesHealth(),
        fetchSourcesStats()
      ])
      const map = new Map<string, SourceHealthItem>()
      for (const h of health?.sources ?? []) map.set(h.name, h)
      healthMap.value = map
      statsApi.value = statsRes
      rows.value = buildRows(sourcesRes.data ?? [], map)
    } catch (err) {
      console.error('[multi-source-comparison] 加载失败:', err)
      ElMessage.error('数据源状态加载失败，请稍后重试')
    } finally {
      loading.value = false
    }
  }

  onMounted(loadAll)
</script>

<style scoped>
  .msc-page {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .msc-stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 12px;
  }

  .msc-stat-card {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 14px 18px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color-light);
    border-radius: 8px;
  }

  .msc-stat-card__label {
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }

  .msc-stat-card__value {
    font-size: 24px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--el-text-color-primary);
  }

  .msc-stat-card--success .msc-stat-card__value {
    color: var(--el-color-success);
  }

  .msc-stat-card--danger .msc-stat-card__value {
    color: var(--el-color-danger);
  }

  .msc-stat-card--warning .msc-stat-card__value {
    color: var(--el-color-warning);
  }

  .msc-filters {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
  }

  .msc-filter-select {
    width: 180px;
  }

  .msc-source-name {
    font-weight: 500;
  }

  .msc-muted {
    color: var(--el-text-color-placeholder);
  }
</style>
