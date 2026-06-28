<template>
  <div class="tab-content">
    <div class="chart-description" style="margin-bottom: 16px">
      <div class="desc-title">
        <i class="ri-information-line"></i>
        模型说明
      </div>
      <ul class="desc-list">
        <li
          >固定利差收入
          <strong>I = (客户服务费率 - 资金考核费率) × 资金占用</strong>，是年利润上限</li
        >
        <li>每次交易产生固定成本 <strong>c</strong>，总交易成本随次数线性累积</li>
        <li>净利润率、资金利润率、毛利率均随交易次数增加而线性下降</li>
        <li>盈亏平衡点 <strong>n* = I / c</strong>，超过则亏损</li>
      </ul>
    </div>

    <div class="chart-info" style="flex-wrap: wrap; gap: 12px">
      <div class="info-item">
        <span class="label">业务模式：</span>
        <span
          class="value"
          :style="{ color: isAgentModeForFreq ? 'var(--art-success)' : 'var(--art-primary)' }"
        >
          {{ isAgentModeForFreq ? '代理' : '自营' }}
        </span>
      </div>
      <div class="info-item">
        <span class="label">客户服务费率：</span>
        <span class="value highlight">{{ freqParams.clientServiceFeeRate.toFixed(2) }}%</span>
      </div>
      <div class="info-item">
        <span class="label">资金考核费率：</span>
        <span class="value highlight">{{ freqParams.fundAssessmentRate.toFixed(2) }}%</span>
      </div>
      <div class="info-item">
        <span class="label">平均资金占用：</span>
        <span class="value highlight">¥{{ freqFmt(freqParams.avgFundOccupation) }}</span>
      </div>
      <div class="info-item">
        <span class="label">年利差收入 I：</span>
        <span class="value highlight positive">¥{{ freqFmt(freqParams.annualSpreadIncome) }}</span>
      </div>
      <div class="info-item">
        <span class="label">盈亏平衡次数 n*：</span>
        <span class="value highlight" :class="{ warn: freqParams.breakEvenN < 10 }">
          {{ freqParams.breakEvenN.toFixed(1) }} 次
        </span>
      </div>
    </div>

    <div class="sensitivity-config" style="margin-bottom: 16px">
      <div class="config-title">参数配置</div>
      <div class="config-items">
        <div class="config-item">
          <span class="label">单次交易成本 c：</span>
          <ElInputNumber
            v-model="freqCostPerTrade"
            :min="0"
            :step="100"
            :precision="0"
            size="small"
            style="width: 140px"
          />
          <span class="unit">元/次</span>
        </div>
        <div class="config-item">
          <span class="label">展示最大次数：</span>
          <ElInputNumber
            v-model="freqMaxN"
            :min="10"
            :max="500"
            :step="10"
            size="small"
            style="width: 110px"
          />
          <span class="unit">次</span>
        </div>
        <div class="config-item">
          <span class="label">展示指标：</span>
          <ElCheckboxGroup v-model="freqSelectedMetrics" size="small">
            <ElCheckboxButton value="netProfitRate">净利润率</ElCheckboxButton>
            <ElCheckboxButton value="fundProfitRate">资金利润率</ElCheckboxButton>
            <ElCheckboxButton value="grossMargin">毛利率</ElCheckboxButton>
            <ElCheckboxButton value="revenue">营业收入</ElCheckboxButton>
          </ElCheckboxGroup>
        </div>
      </div>
    </div>

    <div ref="freqChartRef" class="chart-container"></div>

    <div class="profit-breakdown" style="margin-top: 20px">
      <div class="breakdown-title">分段明细</div>
      <div style="overflow-x: auto">
        <table style="width: 100%; font-size: 0.84rem; border-collapse: collapse">
          <thead>
            <tr style="background: var(--art-hover-color)">
              <th style="padding: 8px 12px; color: var(--art-primary); text-align: left"
                >交易次数</th
              >
              <th style="padding: 8px 12px; color: var(--art-primary); text-align: right"
                >总交易成本</th
              >
              <th style="padding: 8px 12px; color: var(--art-primary); text-align: right"
                >净利润</th
              >
              <th style="padding: 8px 12px; color: var(--art-primary); text-align: right"
                >净利润率</th
              >
              <th style="padding: 8px 12px; color: var(--art-primary); text-align: right"
                >资金利润率</th
              >
              <th style="padding: 8px 12px; color: var(--art-primary); text-align: right"
                >毛利率</th
              >
              <th style="padding: 8px 12px; color: var(--art-primary); text-align: right"
                >营业收入</th
              >
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in freqTableRows"
              :key="row.n"
              :style="{
                background: row.isBreakEven
                  ? 'var(--art-gray-100)'
                  : row.isLoss
                    ? 'var(--art-gray-100)'
                    : '',
                color: row.isLoss ? 'var(--chart-7)' : row.isBreakEven ? '#e07b00' : '',
                fontWeight: row.isBreakEven ? 700 : 400,
                borderBottom: '1px solid var(--art-gray-200)'
              }"
            >
              <td style="padding: 7px 12px; text-align: left">
                {{ row.n }}{{ row.isBreakEven ? ' ★ 平衡点' : '' }}
              </td>
              <td style="padding: 7px 12px; text-align: right">¥{{ freqFmt(row.tradingCost) }}</td>
              <td style="padding: 7px 12px; text-align: right">¥{{ freqFmt(row.netProfit) }}</td>
              <td style="padding: 7px 12px; text-align: right"
                >{{ row.netProfitRate.toFixed(2) }}%</td
              >
              <td style="padding: 7px 12px; text-align: right"
                >{{ row.fundProfitRate.toFixed(2) }}%</td
              >
              <td style="padding: 7px 12px; text-align: right"
                >{{ row.grossMargin.toFixed(2) }}%</td
              >
              <td style="padding: 7px 12px; text-align: right">¥{{ freqFmt(row.revenue) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, type Ref } from 'vue'
  import { useTradingFrequencyChart } from '../composables/useTradingFrequencyChart'
  import type { BusinessTableRow } from '../composables/sharedChartTypes'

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
    updateFreqChart,
    disposeFreqChart,
    resizeFreqChart,
    freqChartInstance: _freqChartInstance
  } = useTradingFrequencyChart(
    computed(() => props.businessData),
    activeTab
  )

  import { onMounted, onUnmounted } from 'vue'

  onMounted(() => {
    initFreqChart()
  })

  onUnmounted(() => {
    disposeFreqChart()
  })

  defineExpose({ resizeFreqChart })
</script>
