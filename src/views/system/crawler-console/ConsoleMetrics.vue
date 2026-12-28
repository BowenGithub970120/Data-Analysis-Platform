<template>
  <section class="console-metrics" aria-label="运行指标">
    <div class="console-metrics__row">
      <!-- 焦点数字 22px/700 主色，角标大写等宽（对齐 demo .kpi） -->
      <div class="console-metric console-metric--focus">
        <span class="console-metric__top">
          <span class="console-metric__k">今日新增</span>
          <span class="console-metric__tag">TODAY</span>
        </span>
        <span class="console-metric__v">{{ displayTotalToday }}</span>
        <span class="console-metric__bar" aria-hidden="true"><i /></span>
      </div>
      <!-- 运行中卡整体可点：保留「活跃数据源 → 定位状态表」入口，同时对齐 demo 五项节奏 -->
      <button
        type="button"
        class="console-metric-btn console-metric"
        aria-label="运行中数据源，点击定位状态表"
        @click="emit('show-active')"
      >
        <span class="console-metric__top">
          <span class="console-metric__k">运行中 / 总源</span>
          <span class="console-metric__tag">LIVE</span>
        </span>
        <span class="console-metric__v console-metric__v--success">
          {{ displayRunning }}
          <span class="console-metric__denom">/ {{ displayTotal }}</span>
        </span>
        <span class="console-metric__bar" aria-hidden="true">
          <i class="is-success" :style="{ width: `${runningPct}%` }" />
        </span>
      </button>
      <!-- 异常项可点通道（VISUAL-SPEC §4.3）：颜色 / 文案 / hover / aria-pressed -->
      <button
        type="button"
        class="console-metric-btn console-metric"
        :aria-pressed="exceptionFilterActive"
        aria-label="异常与待授权，点击筛选，再次点击取消筛选"
        @click="emit('toggle-exception-filter')"
      >
        <span class="console-metric__top">
          <span class="console-metric__k">异常 / 待授权</span>
          <span class="console-metric__tag">ALERT</span>
        </span>
        <span class="console-metric__v console-metric__v--danger">{{ displayException }}</span>
        <span class="console-metric__bar" aria-hidden="true">
          <i class="is-error" :style="{ width: `${exceptionPct}%` }" />
        </span>
      </button>
      <div class="console-metric">
        <span class="console-metric__top">
          <span class="console-metric__k">累计记录</span>
          <span class="console-metric__tag">ROWS</span>
        </span>
        <span class="console-metric__v">{{ displayTotalRecords }}</span>
        <span class="console-metric__bar" aria-hidden="true"><i /></span>
      </div>
      <div class="console-metric">
        <span class="console-metric__top">
          <span class="console-metric__k">最近更新</span>
          <span class="console-metric__tag">SYNC</span>
        </span>
        <span class="console-metric__v console-metric__v--sm">{{ displayLatest }}</span>
        <span class="console-metric__note">{{ latestSourceLabel }}</span>
      </div>
    </div>
    <!-- 空态说明：区分「连接中」与「暂无数据」，避免用户把「—」误读为 0 -->
    <p v-if="emptyHint" class="console-metrics__hint" role="status">
      {{ emptyHint }}
    </p>
  </section>
</template>

<script setup lang="ts">
  /**
   * ConsoleMetrics — 5 项指标卡（对齐 demo .kpi 视觉，口径沿用既有 ConsoleKpiSummary）
   *
   * - 口径冻结：异常数 = error + auth（kpi.exceptionCount）；运行中 = 真实状态计数
   *   （activeCount / sourceCount）；时间戳全页唯一（只在此处展示 kpi.latestUpdate）
   * - 全部数值 tabular-nums，5s 刷新不跳动；数字项 white-space: nowrap
   * - 五项顺序与 demo 对齐：今日新增 / 运行中·总源 / 异常·待授权 / 累计记录 / 最近更新
   */
  import { computed } from 'vue'
  import type { ConsoleKpiSummary } from './composables/console-source-registry'
  import { displayConsoleSourceLabel } from './console-source-labels'

  const props = withDefaults(
    defineProps<{
      kpi: ConsoleKpiSummary
      loading?: boolean
      connected?: boolean
      /** 异常筛选选中态：与状态表 statusFilter 同步（裁定 C1，同一状态两个视图） */
      exceptionFilterActive?: boolean
    }>(),
    { loading: false, connected: false, exceptionFilterActive: false }
  )

  const emit = defineEmits<{
    /** 与状态表「异常」chip 同步切换同一个筛选状态 */
    (e: 'toggle-exception-filter'): void
    /** 「活跃 N 项」：滚动到状态表 */
    (e: 'show-active'): void
  }>()

  const isConnecting = computed(() => props.loading && !props.connected)
  const DASH = '—'

  const displayTotalToday = computed(() => {
    if (props.kpi.totalToday === null) return DASH
    return `+${props.kpi.totalToday.toLocaleString()}`
  })

  const displayRunning = computed(() =>
    isConnecting.value || props.kpi.activeCount === null ? DASH : String(props.kpi.activeCount)
  )

  const displayTotal = computed(() =>
    isConnecting.value || props.kpi.sourceCount === null ? DASH : String(props.kpi.sourceCount)
  )

  const displayException = computed(() =>
    props.kpi.exceptionCount === null ? '—' : String(props.kpi.exceptionCount)
  )

  const displayLatest = computed(() => props.kpi.latestUpdate?.slice(5, 16) || '—')

  /** 仅展示真实有分母的占比，无分母时保留空轨道，不伪造填充宽度 */
  const runningPct = computed(() => {
    const active = props.kpi.activeCount
    const total = props.kpi.sourceCount
    return active === null || total === null || total === 0
      ? 0
      : Math.min(100, Math.round((active / total) * 100))
  })

  const exceptionPct = computed(() => {
    const exception = props.kpi.exceptionCount
    const total = props.kpi.sourceCount
    return exception === null || total === null || total === 0
      ? 0
      : Math.min(100, Math.round((exception / total) * 100))
  })

  const displayTotalRecords = computed(() => {
    const n = props.kpi.totalRecords
    if (n === null) return DASH
    return new Intl.NumberFormat('zh-CN', {
      notation: 'compact',
      maximumFractionDigits: 2
    }).format(n)
  })

  const latestSourceLabel = computed(() =>
    props.kpi.latestSource
      ? `${displayConsoleSourceLabel(props.kpi.latestSource)} · 自动刷新 5s`
      : '自动刷新 · 5s'
  )

  /**
   * 空态说明：五项指标中只要有任意一项拿不到真实数值，
   * 就说明原因（连接中 / 尚未采集到数据），而不是让「—」孤立呈现。
   * 口径诚实：无法区分「没有数据」与「接口未返回」时不臆测，只说明已知事实。
   */
  const emptyHint = computed(() => {
    if (isConnecting.value) return '正在连接数据源，指标将在连接成功后显示'
    const k = props.kpi
    const allEmpty =
      k.totalToday === null &&
      k.activeCount === null &&
      k.sourceCount === null &&
      k.exceptionCount === null &&
      k.totalRecords === null
    if (allEmpty) return '暂无数据源指标：请先在「Cattle Global」中触发一次采集'
    const anyEmpty =
      k.totalToday === null ||
      k.activeCount === null ||
      k.sourceCount === null ||
      k.exceptionCount === null ||
      k.totalRecords === null
    if (anyEmpty) return '部分指标暂无数据：对应数据源尚未完成首次采集'
    return ''
  })
</script>

<style scoped lang="scss" src="./styles/console-metrics.scss"></style>
