<template>
  <section class="console-metrics" aria-label="运行指标">
    <div class="console-metrics__row">
      <!-- 焦点数字 24px/600 主色；其余 14px/500 中性墨（24/14，不是 26/20） -->
      <div class="console-metric console-metric--focus">
        <span class="console-metric__v">{{ displayTotalToday }}</span>
        <span class="console-metric__k">今日新增</span>
      </div>
      <div class="console-metric">
        <span class="console-metric__v">{{ displayRatio }}</span>
        <span class="console-metric__k">运行中</span>
      </div>
      <!-- 异常项 4 条可点通道（VISUAL-SPEC §4.3）：颜色 / 文案 / hover / aria-pressed 下划线 -->
      <button
        type="button"
        class="console-metric-btn console-metric"
        :aria-pressed="exceptionFilterActive"
        aria-label="异常与待授权，点击筛选，再次点击取消筛选"
        @click="emit('toggle-exception-filter')"
      >
        <span class="console-metric__v console-metric--error">{{ displayException }}</span>
        <span class="console-metric__k">异常 · 点击筛选</span>
      </button>
      <div class="console-metric">
        <span class="console-metric__v">{{ displayLatest }}</span>
        <span class="console-metric__k">最近更新</span>
      </div>
      <span class="console-metrics__end">
        <button type="button" class="console-metrics__active" @click="emit('show-active')">
          活跃 {{ displayActiveCount }} 项
        </button>
      </span>
    </div>
  </section>
</template>

<script setup lang="ts">
  /**
   * ConsoleMetrics — 5 项指标行（Rule 2，24/14 双字阶）
   *
   * - 数据形状沿用既有 ConsoleKpiStrip 的 props（ConsoleKpiSummary，composables 只读不改）
   * - 口径冻结：异常数 = error + auth（kpi.exceptionCount）；运行中 = 真实状态计数
   *   （activeCount / sourceCount）；时间戳全页唯一（只在此处展示 kpi.latestUpdate）
   * - 全部数值 tabular-nums，5s 刷新不跳动；数字项 white-space: nowrap
   * - 替代 ConsoleKpiStrip + ConsoleRuntimeSummary（活跃数按裁定 C1 下沉到行末）
   */
  import { computed } from 'vue'
  import type { ConsoleKpiSummary } from './composables/console-source-registry'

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

  const displayRatio = computed(() => {
    if (isConnecting.value || props.kpi.activeCount === null || props.kpi.sourceCount === null) {
      return '—'
    }
    return `${props.kpi.activeCount} / ${props.kpi.sourceCount}`
  })

  const displayException = computed(() =>
    props.kpi.exceptionCount === null ? '—' : String(props.kpi.exceptionCount)
  )

  const displayLatest = computed(() => props.kpi.latestUpdate?.slice(5, 16) || '—')

  const displayActiveCount = computed(() =>
    props.kpi.activeCount === null ? '—' : String(props.kpi.activeCount)
  )
</script>

<style scoped lang="scss" src="./styles/console-metrics.scss"></style>
