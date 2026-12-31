<template>
  <div class="trading-frequency">
    <div class="analysis-verdict" :class="hasSpread ? 'is-ok' : 'is-warn'">
      <i :class="hasSpread ? 'ri-checkbox-circle-line' : 'ri-error-warning-line'"></i>
      <span>
        {{ modeLabel }}模式：固定利差收入 I <b>¥{{ freqFmt(freqParams.annualSpreadIncome) }}</b
        >，盈亏平衡次数 <b>{{ freqParams.breakEvenN.toFixed(1) }}</b> 次
      </span>
    </div>

    <section class="freq-config">
      <div class="freq-config__head">
        <i class="ri-equalizer-line"></i>
        <span>参数配置</span>
      </div>
      <div class="freq-config__items">
        <div class="config-item">
          <span class="config-item__label">单次交易成本 c</span>
          <ElInputNumber
            v-model="freqCostPerTrade"
            :min="0"
            :step="100"
            :precision="0"
            size="small"
            class="config-item__number"
          />
          <span class="config-item__unit">元/次</span>
        </div>
        <div class="config-item">
          <span class="config-item__label">展示最大次数</span>
          <ElInputNumber
            v-model="freqMaxN"
            :min="10"
            :max="500"
            :step="10"
            size="small"
            class="config-item__number"
          />
          <span class="config-item__unit">次</span>
        </div>
      </div>
    </section>

    <div class="analysis-grid">
      <AnalysisCard title="交易频次曲线" :sub="`0 – ${freqMaxN} 次`">
        <template #actions>
          <ElCheckboxGroup v-model="freqSelectedMetrics" size="small">
            <ElCheckboxButton value="netProfitRate">净利润率</ElCheckboxButton>
            <ElCheckboxButton value="fundProfitRate">资金利润率</ElCheckboxButton>
            <ElCheckboxButton value="grossMargin">毛利率</ElCheckboxButton>
            <ElCheckboxButton value="revenue">营业收入</ElCheckboxButton>
          </ElCheckboxGroup>
        </template>
        <div ref="freqChartRef" class="analysis-chart freq-chart"></div>
        <p class="analysis-note">
          横轴为年交易次数 n，纵轴随右侧所选指标变化；曲线越过零点即为亏损区间。
        </p>
      </AnalysisCard>

      <AnalysisCard title="频次指标">
        <div class="analysis-metric">
          <span class="analysis-metric__label">业务模式</span>
          <span class="analysis-metric__value">{{ modeLabel }}</span>
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">客户服务费率</span>
          <span class="analysis-metric__value"
            >{{ freqParams.clientServiceFeeRate.toFixed(2) }}%</span
          >
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">资金考核费率</span>
          <span class="analysis-metric__value"
            >{{ freqParams.fundAssessmentRate.toFixed(2) }}%</span
          >
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">平均资金占用</span>
          <span class="analysis-metric__value">¥{{ freqFmt(freqParams.avgFundOccupation) }}</span>
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">年利差收入 I</span>
          <span class="analysis-metric__value" :class="hasSpread ? 'is-up' : 'is-down'"
            >¥{{ freqFmt(freqParams.annualSpreadIncome) }}</span
          >
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">盈亏平衡次数 n*</span>
          <span class="analysis-metric__value">{{ freqParams.breakEvenN.toFixed(1) }} 次</span>
        </div>
        <div class="analysis-metric">
          <span class="analysis-metric__label">基准净利润</span>
          <span class="analysis-metric__value">¥{{ freqFmt(freqParams.baseNetProfit) }}</span>
        </div>

        <p class="analysis-note">
          固定利差收入 I =（客户服务费率 − 资金考核费率）× 平均资金占用，是年利润上限；每次交易成本
          c 随次数线性累积，n* = I / c 为盈亏平衡点。
        </p>
      </AnalysisCard>
    </div>

    <AnalysisCard title="分段明细" :sub="`0 – ${freqMaxN} 次`" class="freq-detail">
      <div class="freq-table-wrap">
        <table class="freq-table">
          <thead>
            <tr>
              <th>交易次数</th>
              <th>总交易成本</th>
              <th>净利润</th>
              <th>净利润率</th>
              <th>资金利润率</th>
              <th>毛利率</th>
              <th>营业收入</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in freqTableRows"
              :key="row.n"
              :class="{ 'is-breakeven': row.isBreakEven, 'is-loss': row.isLoss }"
            >
              <td>
                {{ row.n }}
                <span v-if="row.isBreakEven" class="freq-table__tag">平衡点</span>
              </td>
              <td>¥{{ freqFmt(row.tradingCost) }}</td>
              <td>¥{{ freqFmt(row.netProfit) }}</td>
              <td>{{ row.netProfitRate.toFixed(2) }}%</td>
              <td>{{ row.fundProfitRate.toFixed(2) }}%</td>
              <td>{{ row.grossMargin.toFixed(2) }}%</td>
              <td>¥{{ freqFmt(row.revenue) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </AnalysisCard>
  </div>
</template>

<script setup lang="ts">
  import { computed, type Ref } from 'vue'
  import { useTradingFrequencyChart } from '../composables/useTradingFrequencyChart'
  import type { BusinessTableRow } from '../composables/sharedChartTypes'
  import AnalysisCard from './analysis/AnalysisCard.vue'

  const props = defineProps<{
    businessData: BusinessTableRow
  }>()

  const activeTab = { value: 'tradingFreq' } as Ref<string>

  const {
    freqChartRef,
    freqCostPerTrade,
    freqMaxN,
    freqSelectedMetrics,
    isAgentModeForFreq,
    freqParams,
    freqTableRows,
    freqFmt,
    initFreqChart,
    disposeFreqChart,
    resizeFreqChart,
    freqChartInstance: _freqChartInstance
  } = useTradingFrequencyChart(
    computed(() => props.businessData),
    activeTab
  )

  /** 展示映射：沿用现有 computed，不新增计算 */
  const modeLabel = computed(() => (isAgentModeForFreq.value ? '代理' : '自营'))

  const hasSpread = computed(() => freqParams.value.annualSpreadIncome > 0)

  import { onMounted, onUnmounted } from 'vue'

  onMounted(() => {
    initFreqChart()
  })

  onUnmounted(() => {
    disposeFreqChart()
  })

  defineExpose({ resizeFreqChart })
</script>

<style scoped lang="scss">
  @use '../styles/analysis.scss' as *;

  // 参数配置：单行收敛的控件条
  .freq-config {
    padding: 10px 14px 12px;
    margin-bottom: 14px;
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: 8px;
  }

  .freq-config__head {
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

  .freq-config__items {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 22px;
    align-items: center;
  }

  .config-item {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .config-item__label {
    font-size: 12px;
    color: var(--art-gray-500);
  }

  .config-item__unit {
    font-size: 11.5px;
    color: var(--art-gray-500);
  }

  .config-item__number {
    width: 110px;
  }

  // 多序列双轴图略高于默认图表高度
  .freq-chart {
    height: 240px;
  }

  .freq-detail {
    margin-top: 14px;
  }

  .freq-table-wrap {
    overflow-x: auto;
  }

  .freq-table {
    width: 100%;
    font-size: 12.5px;
    border-collapse: collapse;

    th {
      padding: 0 12px 8px;
      font-weight: 500;
      color: var(--art-gray-500);
      text-align: right;
      white-space: nowrap;
      border-bottom: 1px solid var(--default-border);
    }

    td {
      padding: 7px 12px;
      font-variant-numeric: tabular-nums;
      color: var(--art-gray-900);
      text-align: right;
      white-space: nowrap;
      border-bottom: 1px solid var(--default-border);
    }

    th:first-child,
    td:first-child {
      text-align: left;
    }

    tbody tr:last-child td {
      border-bottom: 0;
    }

    tr.is-breakeven td {
      font-weight: 600;
      color: var(--art-primary);
    }

    tr.is-loss td {
      color: var(--state-error);
    }
  }

  .freq-table__tag {
    display: inline-flex;
    align-items: center;
    height: 16px;
    padding: 0 5px;
    margin-left: 6px;
    font-size: 10.5px;
    color: var(--art-primary);
    text-align: center;
    background: color-mix(in oklch, var(--art-primary) 12%, transparent);
    border-radius: 3px;
  }
</style>
