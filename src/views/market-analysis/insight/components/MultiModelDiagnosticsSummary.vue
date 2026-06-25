<template>
  <ElCard shadow="never" class="art-custom-card model-summary-card">
    <template #header>
      <div class="panel-header panel-header--stack">
        <div>
          <span>多模型诊断概览</span>
          <span class="panel-subtitle"
            >{{ candidateCount }} 个模型的回测指标对比，按 MAPE 升序排列；点击行可切换 chip
            显隐</span
          >
        </div>
        <div class="panel-header__actions">
          <ElTag size="small" type="info">{{ visibleCount }} / {{ candidateCount }} 已选</ElTag>
          <ElButton
            link
            size="small"
            type="primary"
            :disabled="candidateCount === 0"
            @click="onToggleAll"
          >
            {{ isAllVisible ? '全不选' : '全选' }}
          </ElButton>
        </div>
      </div>
    </template>

    <div v-if="candidateCount === 0" class="model-summary__empty">
      <ElEmpty description="暂无诊断数据，请先完成模型训练" :image-size="60" />
    </div>

    <div v-else class="model-summary__scroll">
      <table class="model-summary__table">
        <thead>
          <tr>
            <th class="col-rank">#</th>
            <th class="col-vis">显隐</th>
            <th class="col-name">模型</th>
            <th class="col-cat">类别</th>
            <th class="col-status">状态</th>
            <th class="col-metric">MAPE</th>
            <th class="col-metric">RMSE</th>
            <th class="col-metric">MBE</th>
            <th class="col-metric">峰值偏差</th>
            <th class="col-meta">Ljung-Box p</th>
            <th class="col-meta">样本量</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(row, idx) in sortedRows"
            :key="row.key"
            class="model-summary__row"
            :class="{ 'is-hidden': !isVisible(row.key) }"
          >
            <td class="col-rank">
              <span class="model-summary__rank" :class="rankTone(idx)">{{ idx + 1 }}</span>
            </td>
            <td class="col-vis">
              <ElCheckTag
                :checked="isVisible(row.key)"
                :style="chipStyle(row.key)"
                class="model-summary__chip"
                @change="onToggle(row.key)"
              >
                <span class="model-summary__dot" :style="dotStyle(row.key)"></span>
              </ElCheckTag>
            </td>
            <td class="col-name">
              <div class="model-summary__name">
                <span class="model-summary__color-bar" :style="dotStyle(row.key)"></span>
                <strong>{{ row.label }}</strong>
                <span class="model-summary__key">{{ row.key }}</span>
              </div>
            </td>
            <td class="col-cat">
              <ElTag size="small" :type="categoryTone(row.category)">{{ row.category }}</ElTag>
            </td>
            <td class="col-status">
              <ElTooltip
                v-if="row.status === 'failed'"
                :content="row.errorMessage || '训练失败'"
                placement="top"
              >
                <ElTag size="small" type="danger">失败</ElTag>
              </ElTooltip>
              <ElTag v-else size="small" type="success">成功</ElTag>
            </td>
            <td class="col-metric" :class="mapeTone(row.mape)">
              {{ formatPercentSafe(row.mape) }}
            </td>
            <td class="col-metric">{{ formatNumberSafe(row.rmse) }}</td>
            <td class="col-metric" :class="mbeTone(row.mbe)">{{ formatNumberSafe(row.mbe) }}</td>
            <td class="col-metric">{{ formatNumberSafe(row.peakDeviation) }}</td>
            <td class="col-meta">{{ formatPValue(row.lbPvalue) }}</td>
            <td class="col-meta">{{ row.sampleSize ?? '样本量不足' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </ElCard>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { ElCard, ElEmpty, ElTag, ElButton, ElCheckTag } from 'element-plus'
  import type { ModelDiagnosticsData } from '@/api/market/market-insight'

  interface SummaryRow {
    key: string
    label: string
    category: string
    mape: number | null
    rmse: number | null
    mbe: number | null
    peakDeviation: number | null
    lbPvalue: number | null
    sampleSize: number | null
    status?: string
    errorMessage?: string | null
  }

  const props = defineProps<{
    /** modelKey → 诊断数据；用于派生候选列表 + 派生 sample size / lbPvalue */
    diagnosticsMap: Record<string, ModelDiagnosticsData>
    /** modelKey → 中文显示名 */
    labelOf: (key: string) => string
    /** modelKey → 稳定颜色（用于 dot 标识） */
    colorOf: (key: string) => string
    /** 当前可见集合 */
    visibleModelKeys: Set<string>
    /** 当前是否全选 */
    isAllVisible: boolean
    /** modelKey → 指标数据（来自 modelDetailMap + modelResults 双源合并） */
    metricsLookup?: Record<
      string,
      {
        mape?: number | null
        rmse?: number | null
        mbe?: number | null
        peak_deviation?: number | null
        lb_pvalue?: number | null
        sample_size?: number | null
        status?: string
        error_message?: string | null
      }
    >
  }>()

  const emit = defineEmits<{
    (e: 'toggle-model', key: string): void
    (e: 'toggle-all', visible: boolean): void
  }>()

  /** 候选 modelKey 集合（与多模型图保持一致） */
  const candidateKeys = computed<string[]>(() => Object.keys(props.diagnosticsMap ?? {}).sort())

  const candidateCount = computed(() => candidateKeys.value.length)
  const visibleCount = computed(() => props.visibleModelKeys.size)

  /** 派生每个模型的汇总行 */
  const rows = computed<SummaryRow[]>(() => {
    return candidateKeys.value.map((key) => {
      const diag = props.diagnosticsMap[key]
      const metric = props.metricsLookup?.[key] || {}
      // 类别：is_time_series=false 的归为 "其他"
      const isTimeSeries = diag?.is_time_series === true
      return {
        key,
        label: props.labelOf(key),
        category: isTimeSeries ? '时间序列' : '其他',
        mape: metric.mape ?? null,
        rmse: metric.rmse ?? null,
        mbe: metric.mbe ?? null,
        peakDeviation: metric.peak_deviation ?? null,
        lbPvalue: metric.lb_pvalue ?? null,
        sampleSize: metric.sample_size ?? null,
        status: metric.status ?? 'success',
        errorMessage: metric.error_message ?? null
      }
    })
  })

  /** 按 MAPE 升序：NaN 排最后 */
  const sortedRows = computed<SummaryRow[]>(() =>
    [...rows.value].sort((a, b) => {
      const av = a.mape ?? Number.POSITIVE_INFINITY
      const bv = b.mape ?? Number.POSITIVE_INFINITY
      return av - bv
    })
  )

  function isVisible(key: string): boolean {
    return props.visibleModelKeys.has(key)
  }
  function onToggle(key: string) {
    emit('toggle-model', key)
  }
  function onToggleAll() {
    emit('toggle-all', !props.isAllVisible)
  }

  function chipStyle(key: string) {
    const color = props.colorOf(key)
    const visible = isVisible(key)
    return {
      borderColor: color,
      backgroundColor: visible ? `color-mix(in srgb, ${color} 18%, transparent)` : 'transparent'
    }
  }
  function dotStyle(key: string) {
    return { backgroundColor: props.colorOf(key) }
  }

  function categoryTone(cat: string): 'primary' | 'success' | 'warning' | 'info' {
    switch (cat) {
      case '时间序列':
        return 'primary'
      case '其他':
        return 'info'
      default:
        return 'info'
    }
  }

  function rankTone(idx: number): string {
    if (idx === 0) return 'gold'
    if (idx === 1) return 'silver'
    if (idx === 2) return 'bronze'
    return 'normal'
  }
  function mapeTone(v: number | null): string {
    if (v === null || Number.isNaN(v)) return ''
    if (v < 5) return 'metric--good'
    if (v < 15) return 'metric--ok'
    return 'metric--warn'
  }
  function mbeTone(v: number | null): string {
    if (v === null || Number.isNaN(v)) return ''
    if (Math.abs(v) < 0.01) return ''
    return v > 0 ? 'metric--warm' : 'metric--cool'
  }

  function formatPercentSafe(v: number | null | undefined, fallback = '样本量不足'): string {
    if (v === null || v === undefined || Number.isNaN(v)) return fallback
    const n = Number(v)
    if (Math.abs(n) < 0.01) return n.toFixed(4) + '%'
    if (Math.abs(n) < 1) return n.toFixed(3) + '%'
    if (Math.abs(n) < 100) return n.toFixed(2) + '%'
    return n.toFixed(0) + '%'
  }
  function formatNumberSafe(v: number | null | undefined, fallback = '样本量不足'): string {
    if (v === null || v === undefined || Number.isNaN(v)) return fallback
    const n = Number(v)
    const abs = Math.abs(n)
    if (abs === 0) return '0'
    if (abs < 1) return n.toFixed(3)
    if (abs < 100) return n.toFixed(2)
    if (abs < 10000) return n.toFixed(1)
    return n.toFixed(0)
  }
  function formatPValue(v: number | null | undefined, fallback = '样本量不足'): string {
    if (v === null || v === undefined || Number.isNaN(v)) return fallback
    const n = Number(v)
    if (n < 0.001) return '< 0.001'
    return n.toFixed(3)
  }
</script>

<style lang="scss" scoped>
  .model-summary-card {
    margin-bottom: 16px;
  }

  .panel-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;

    &__actions {
      display: flex;
      align-items: center;
      gap: 8px;
    }
  }

  .panel-subtitle {
    display: block;
    font-size: 12px;
    color: var(--el-text-color-secondary);
    margin-top: 2px;
  }

  .model-summary__empty {
    padding: 24px 0;
  }

  .model-summary__scroll {
    width: 100%;
    overflow-x: auto;
  }

  .model-summary__table {
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    font-size: 12px;

    thead th {
      position: sticky;
      top: 0;
      background: var(--el-fill-color-light);
      color: var(--el-text-color-regular);
      font-weight: 600;
      padding: 8px 10px;
      text-align: left;
      border-bottom: 1px solid var(--el-border-color-lighter);
      white-space: nowrap;
      z-index: 1;
    }

    tbody td {
      padding: 8px 10px;
      border-bottom: 1px solid var(--el-border-color-lighter);
      vertical-align: middle;
    }

    .col-rank {
      width: 36px;
      text-align: center;
    }
    .col-vis {
      width: 36px;
      text-align: center;
    }
    .col-name {
      min-width: 160px;
    }
    .col-cat {
      width: 88px;
    }
    .col-metric {
      width: 90px;
      text-align: right;
      font-variant-numeric: tabular-nums;
    }
    .col-meta {
      width: 88px;
      text-align: right;
      font-variant-numeric: tabular-nums;
      color: var(--el-text-color-secondary);
    }
  }

  .model-summary__rank {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 22px;
    height: 22px;
    border-radius: 50%;
    font-weight: 700;
    font-size: 11px;
    line-height: 1;
    color: var(--el-text-color-secondary);
    background: var(--el-fill-color-light);

    &.gold {
      background: linear-gradient(135deg, #f5b400 0%, #f2994a 100%);
      color: #fff;
    }
    &.silver {
      background: linear-gradient(135deg, #c0c4cc 0%, #909399 100%);
      color: #fff;
    }
    &.bronze {
      background: linear-gradient(135deg, #c0844a 0%, #a1624a 100%);
      color: #fff;
    }
  }

  .model-summary__row {
    transition: opacity 0.2s ease;

    &.is-hidden {
      opacity: 0.45;
    }

    &:hover {
      background: var(--el-fill-color-light);
    }
  }

  .model-summary__chip {
    padding: 2px 4px;
  }

  .model-summary__dot {
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 50%;
  }

  .model-summary__name {
    display: flex;
    align-items: center;
    gap: 8px;

    strong {
      font-weight: 600;
    }
  }

  .model-summary__color-bar {
    width: 3px;
    height: 16px;
    border-radius: 2px;
    flex-shrink: 0;
  }

  .model-summary__key {
    font-family: var(--el-font-family-monospace, monospace);
    font-size: 11px;
    color: var(--el-text-color-secondary);
    opacity: 0.7;
  }

  .metric--good {
    color: var(--el-color-success);
    font-weight: 600;
  }
  .metric--ok {
    color: var(--el-color-primary);
  }
  .metric--warn {
    color: var(--el-color-warning);
  }
  .metric--warm {
    color: var(--el-color-warning);
  }
  .metric--cool {
    color: var(--el-color-info);
  }
</style>
