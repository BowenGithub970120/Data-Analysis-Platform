<!-- 资金利润率分析 Tab 组件 -->
<template>
  <div v-loading="loading" class="fund-rate">
    <div class="fund-hero">
      <div class="fund-hero__main">
        <span class="fund-hero__label">当前资金利润率（年化）</span>
        <span class="fund-hero__value" :class="rateTone">{{ currentRate }}<small>%</small></span>
      </div>
      <div class="fund-hero__side">
        <div class="fund-hero__stat">
          <span>持有天数</span>
          <b>{{ costTotalDays }} 天</b>
        </div>
        <div v-if="totalCost" class="fund-hero__stat">
          <span>资金占用</span>
          <b>{{ totalCost }}</b>
        </div>
        <div v-if="fundRevenue" class="fund-hero__stat">
          <span>资金收益</span>
          <b>{{ fundRevenue }}</b>
        </div>
        <div v-if="assessmentRate !== null && assessmentRate !== undefined" class="fund-hero__stat">
          <span>考核费率</span>
          <b>{{ assessmentRate }}%</b>
        </div>
        <div class="fund-hero__stat">
          <span>分析区间</span>
          <b>{{ costStartDate }} – {{ costEndDate }}</b>
        </div>
      </div>
    </div>

    <div class="analysis-verdict" :class="rateTone === 'is-down' ? 'is-warn' : 'is-ok'">
      <i :class="rateTone === 'is-down' ? 'ri-error-warning-line' : 'ri-checkbox-circle-line'"></i>
      <span>
        资金利润率 <b>{{ currentRate }}%</b>（年化），覆盖
        <b>{{ costTotalDays }}</b> 天持有期<template v-if="rateGap !== null">
          ，<b
            >{{ rateGap >= 0 ? '高于' : '低于' }}考核费率
            {{ Math.abs(rateGap).toFixed(2) }} 个百分点</b
          ></template
        >；区间 {{ costStartDate }} – {{ costEndDate }}
      </span>
    </div>

    <div v-if="loading" class="progress-info">
      <ElProgress
        :percentage="loadingTotal > 0 ? Math.round((loadingProgress / loadingTotal) * 100) : 0"
        :format="() => (loadingTotal > 0 ? `${loadingProgress}/${loadingTotal}` : '初始化...')"
        :status="loadingTotal > 0 && loadingProgress >= loadingTotal ? 'success' : ''"
      />
      <div class="progress-text">正在计算资金利润率演变，请稍候...</div>
    </div>

    <AnalysisCard title="资金利润率走势" :sub="rangeLabel">
      <div :ref="bindChartRef" class="analysis-chart"></div>
      <p class="analysis-note">
        按天累计：资金利润率采用复利年化口径，毛利率、净利率与资金收益率为同期对比参考；日期越靠后，持有天数越长。
      </p>
    </AnalysisCard>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import AnalysisCard from '../analysis/AnalysisCard.vue'

  const chartRef = defineModel<HTMLElement | undefined>('chartRef')

  const _props = defineProps<{
    loading: boolean
    loadingProgress: number
    loadingTotal: number
    costStartDate: string
    costEndDate: string
    costTotalDays: number
    currentRate: string
    currentRateClass: string
    /** 以下为可选展示字段：父级未传时整块不渲染 */
    totalCost?: string
    fundRevenue?: string
    assessmentRate?: number | null
  }>()

  /** 与考核费率的差值：仅做减法用于文案，不参与其它计算 */
  const rateGap = computed(() => {
    const rate = Number(_props.currentRate)
    const base = Number(_props.assessmentRate)
    if (_props.assessmentRate === null || _props.assessmentRate === undefined) return null
    if (!Number.isFinite(rate) || !Number.isFinite(base)) return null
    return rate - base
  })

  /** 正负色：沿用现有 currentRateClass 判定，不新增计算 */
  const rateTone = computed(() => {
    if (_props.currentRateClass === 'positive') return 'is-up'
    if (_props.currentRateClass === 'negative') return 'is-down'
    return ''
  })

  const rangeLabel = computed(() => {
    const start = _props.costStartDate || '-'
    const end = _props.costEndDate || '-'
    return `${start} – ${end}`
  })

  /** 将 DOM 元素绑定到 chartRef（通过 defineModel 双向绑定） */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const bindChartRef = (el: any): void => {
    if (el) {
      chartRef.value = el as HTMLElement
    }
  }
</script>

<style scoped lang="scss">
  @use '../../styles/analysis.scss' as *;

  // 顶部读数：大数字 + 右侧关键值
  .fund-hero {
    display: flex;
    gap: 20px;
    align-items: flex-end;
    padding: 16px 18px;
    margin-bottom: 14px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
  }

  .fund-hero__main {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .fund-hero__label {
    font-size: 11.5px;
    color: var(--art-gray-500);
  }

  .fund-hero__value {
    font-size: 30px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--art-gray-900);
    letter-spacing: -0.8px;

    small {
      margin-left: 5px;
      font-size: 12px;
      font-weight: 400;
      color: var(--art-gray-400);
    }

    &.is-up {
      color: var(--state-success);
    }

    &.is-down {
      color: var(--state-error);
    }
  }

  .fund-hero__side {
    display: flex;
    gap: 22px;
    margin-left: auto;
  }

  .fund-hero__stat {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 11.5px;
    color: var(--art-gray-500);

    b {
      font-size: 14px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-900);
    }
  }

  // 计算进度：细进度条 + 一行说明
  .progress-info {
    padding: 12px 14px;
    margin-bottom: 14px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;

    :deep(.el-progress__text) {
      min-width: 56px;
      font-size: 12px !important;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-600);
    }

    :deep(.el-progress-bar__inner) {
      background: var(--art-primary);
    }
  }

  .progress-text {
    margin-top: 8px;
    font-size: 11.5px;
    color: var(--art-gray-500);
  }

  @media (width <= 1080px) {
    .fund-hero {
      flex-direction: column;
      align-items: flex-start;
    }

    .fund-hero__side {
      margin-left: 0;
    }
  }
</style>
