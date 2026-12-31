<!-- 敏感性分析 Tab 组件 -->
<template>
  <div v-loading="loading" class="sensitivity-tab">
    <section class="sensitivity-config">
      <div class="sensitivity-config__head">
        <i class="ri-equalizer-line"></i>
        <span>分析配置</span>
      </div>
      <div class="sensitivity-config__items">
        <div class="config-item">
          <span class="config-item__label">变化幅度</span>
          <ElInputNumber
            v-model="sensitivityConfig.delta"
            :min="0.01"
            :max="0.5"
            :step="0.01"
            :precision="2"
            size="small"
            class="config-item__number"
          />
          <span class="config-item__unit">{{ deltaLabel }}</span>
        </div>
        <div class="config-item">
          <span class="config-item__label">采样间隔</span>
          <ElInputNumber
            v-model="sensitivityConfig.sampleInterval"
            :min="1"
            :max="30"
            size="small"
            class="config-item__number"
          />
          <span class="config-item__unit">天</span>
        </div>
        <div class="config-item">
          <ElCheckbox v-model="sensitivityConfig.useCentralDifference"> 使用中心差分法 </ElCheckbox>
        </div>
        <div class="config-item">
          <span class="config-item__label">分析指标</span>
          <ElRadioGroup v-model="sensitivityTarget" size="small">
            <ElRadioButton value="fundProfitRate">资金利润率</ElRadioButton>
            <ElRadioButton value="netProfit">净利润</ElRadioButton>
            <ElRadioButton value="profitRate">净利润率</ElRadioButton>
          </ElRadioGroup>
        </div>
        <div class="config-item config-item--action">
          <ElButton type="primary" size="small" @click="$emit('recalculate')">
            <i class="ri-refresh-line"></i>
            重新计算
          </ElButton>
        </div>
      </div>
    </section>

    <div v-if="loading" class="progress-info">
      <ElProgress
        :percentage="loadingTotal > 0 ? Math.round((loadingProgress / loadingTotal) * 100) : 0"
        :format="() => (loadingTotal > 0 ? `${loadingProgress}/${loadingTotal}` : '初始化...')"
        :status="loadingTotal > 0 && loadingProgress >= loadingTotal ? 'success' : ''"
      />
      <div class="progress-text"
        >正在计算成本敏感性，请稍候...（{{ loadingProgress }}/{{
          loadingTotal > 0 ? loadingTotal : '...'
        }}）</div
      >
    </div>

    <div class="analysis-grid">
      <AnalysisCard title="敏感性曲线" :sub="metricHint">
        <template #actions>
          <ElRadioGroup v-model="displayMetric" size="small">
            <ElRadioButton value="elasticity">弹性系数</ElRadioButton>
            <ElRadioButton value="absoluteImpact">绝对影响</ElRadioButton>
          </ElRadioGroup>
        </template>
        <div :ref="bindChartRef" class="analysis-chart"></div>
        <p class="analysis-note">
          曲线为各成本项在同一持有天数下的{{ metricLabel }}，越高说明该成本项对「{{
            targetLabel
          }}」的影响越大；图中「今天」虚线标记当前计算日期。
        </p>
      </AnalysisCard>

      <AnalysisCard :title="hasRanking ? '敏感度排序' : '分析口径'">
        <template v-if="hasRanking">
          <div v-for="item in rankingRows" :key="item.name" class="analysis-row">
            <span class="analysis-row__name">{{ item.name }}</span>
            <span class="analysis-row__bar">
              <span class="analysis-row__fill ranking-fill" :style="{ width: item.width }"></span>
            </span>
            <span class="analysis-row__value">{{ item.elasticity.toFixed(2) }}</span>
          </div>

          <p class="analysis-note">
            数值为变量变动 1% 时「{{
              targetLabel
            }}」变动的百分比（弹性）；按弹性绝对值降序排列，条长为相对敏感度。
          </p>
        </template>

        <template v-else>
          <div class="analysis-metric">
            <span class="analysis-metric__label">分析指标</span>
            <span class="analysis-metric__value">{{ targetLabel }}</span>
          </div>
          <div class="analysis-metric">
            <span class="analysis-metric__label">显示指标</span>
            <span class="analysis-metric__value">{{ metricLabel }}</span>
          </div>
          <div class="analysis-metric">
            <span class="analysis-metric__label">变化幅度</span>
            <span class="analysis-metric__value">±{{ deltaLabel }}</span>
          </div>
          <div class="analysis-metric">
            <span class="analysis-metric__label">采样间隔</span>
            <span class="analysis-metric__value">{{ sensitivityConfig.sampleInterval }} 天</span>
          </div>
          <div class="analysis-metric">
            <span class="analysis-metric__label">差分方式</span>
            <span class="analysis-metric__value">{{ methodLabel }}</span>
          </div>
          <div class="analysis-metric">
            <span class="analysis-metric__label">分析周期</span>
            <span class="analysis-metric__value">
              {{ costStartDate }} – {{ costEndDate }}（{{ costTotalDays }} 天）
            </span>
          </div>

          <p class="analysis-note">
            弹性系数 = 成本变动 1% 时目标指标变动的百分比；绝对影响 = 成本变动 ±{{ deltaLabel }}
            时目标指标的变化量。数值越大，该项成本越关键。
          </p>
        </template>
      </AnalysisCard>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { SensitivityConfig } from '../../utils/sensitivityAnalysis'
  import AnalysisCard from '../analysis/AnalysisCard.vue'

  const chartRef = defineModel<HTMLElement | undefined>('chartRef')
  const sensitivityTarget = defineModel<'fundProfitRate' | 'netProfit' | 'profitRate'>(
    'sensitivityTarget',
    { required: true }
  )
  const displayMetric = defineModel<'elasticity' | 'absoluteImpact'>('displayMetric', {
    required: true
  })

  const sensitivityConfig = defineModel<SensitivityConfig>('sensitivityConfig', { required: true })

  const _props = withDefaults(
    defineProps<{
      loading: boolean
      loadingProgress: number
      loadingTotal: number
      costStartDate: string
      costEndDate: string
      costTotalDays: number
      ranking?: Array<{ name: string; elasticity: number }>
    }>(),
    { ranking: () => [] }
  )

  defineEmits<{
    recalculate: []
  }>()

  /** 指标文案：仅做展示映射，沿用现有 model 值 */
  const TARGET_LABELS: Record<'fundProfitRate' | 'netProfit' | 'profitRate', string> = {
    fundProfitRate: '资金利润率',
    netProfit: '净利润',
    profitRate: '净利润率'
  }

  const targetLabel = computed(() => TARGET_LABELS[sensitivityTarget.value])

  const metricLabel = computed(() =>
    displayMetric.value === 'elasticity' ? '弹性系数' : '绝对影响'
  )

  const deltaLabel = computed(() => `${(sensitivityConfig.value.delta * 100).toFixed(0)}%`)

  const methodLabel = computed(() =>
    sensitivityConfig.value.useCentralDifference ? '中心差分' : '前向差分'
  )

  const metricHint = computed(() => `${targetLabel.value} · ${metricLabel.value}`)

  const hasRanking = computed(() => _props.ranking.length > 0)

  /** 占比条宽度 = |elasticity| / 最大绝对值；最大值来自接口返回，不再二次排序 */
  const rankingRows = computed(() => {
    const list = _props.ranking
    const maxAbs = list.reduce((max, item) => Math.max(max, Math.abs(item.elasticity)), 0)
    return list.map((item) => ({
      name: item.name,
      elasticity: item.elasticity,
      width: maxAbs > 0 ? `${(Math.abs(item.elasticity) / maxAbs) * 100}%` : '0%'
    }))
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

  // 分析配置：单行收敛的控件条
  .sensitivity-config {
    padding: 10px 14px 12px;
    margin-bottom: 14px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
  }

  .sensitivity-config__head {
    display: flex;
    gap: 6px;
    align-items: center;
    margin-bottom: 10px;
    font-size: 12.5px;
    font-weight: 600;
    color: var(--art-gray-900);

    i {
      font-size: 14px;
      color: var(--art-gray-500);
    }
  }

  .sensitivity-config__items {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 22px;
    align-items: center;
  }

  .config-item {
    display: flex;
    gap: 8px;
    align-items: center;

    &--action {
      margin-left: auto;

      :deep(.el-button) {
        font-size: 12px;

        i {
          margin-right: 4px;
          font-size: 13px;
        }
      }
    }
  }

  .config-item__label {
    font-size: 12px;
    color: var(--art-gray-500);
  }

  .config-item__unit {
    font-size: 11.5px;
    font-variant-numeric: tabular-nums;
    color: var(--art-gray-500);
  }

  .config-item__number {
    width: 104px;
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

  // 敏感度排序：复用 .analysis-row 骨架，仅补占比条填充色
  .ranking-fill {
    background: var(--art-primary);
  }

  @media (width <= 1080px) {
    .config-item--action {
      margin-left: 0;
    }
  }
</style>
