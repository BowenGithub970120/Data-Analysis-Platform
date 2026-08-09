<template>
  <div v-if="loading" class="tsp-loading">
    <i class="ri-loader-4-line spin"></i><span>正在分析交易闭环...</span>
  </div>
  <div v-else-if="error" class="tsp-msg-hint">
    <i class="ri-information-line"></i> {{ error }}
  </div>
  <template v-else-if="data">
    <div v-if="data.message" class="tsp-msg-hint">
      <i class="ri-information-line"></i> {{ data.message }}
    </div>
    <template v-else>
      <div v-if="data.summary" class="tsp-risk-kpi-grid">
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">闭环数量</div>
          <div class="tsp-risk-kpi__value">{{ summary.round_trip_count }}</div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">胜率</div>
          <div class="tsp-risk-kpi__value" :class="summary.win_rate >= 0.5 ? 'up' : 'down'">
            {{ (summary.win_rate * 100).toFixed(1) }}%
          </div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">平均持仓天数</div>
          <div class="tsp-risk-kpi__value">{{ summary.avg_holding_days.toFixed(1) }}天</div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">平均盈亏</div>
          <div class="tsp-risk-kpi__value" :class="summary.avg_pnl >= 0 ? 'up' : 'down'">
            {{ summary.avg_pnl >= 0 ? '+' : '' }}{{ (summary.avg_pnl * 100).toFixed(2) }}%
          </div>
        </div>
      </div>
      <div class="tsp-chart-row tsp-chart-row--2col">
        <div class="tsp-chart-block">
          <div class="tsp-chart-title">持仓天数分布</div>
          <div ref="rtHoldingEl" class="tsp-chart tsp-chart--short"></div>
        </div>
        <div class="tsp-chart-block">
          <div class="tsp-chart-title">盈亏散点图</div>
          <div ref="rtScatterEl" class="tsp-chart tsp-chart--short"></div>
        </div>
      </div>
      <div v-if="trips?.length" class="tsp-drawdown-table">
        <div class="tsp-chart-title">交易闭环明细（前 {{ Math.min(50, trips.length) }} 条）</div>
        <el-table :data="trips.slice(0, 50)" size="small" stripe style="font-size: 12px">
          <el-table-column prop="symbol" label="标的" width="100" />
          <el-table-column prop="open_date" label="开仓日" width="110" />
          <el-table-column prop="close_date" label="平仓日" width="110" />
          <el-table-column prop="holding_days" label="持仓天" width="80" />
          <el-table-column label="盈亏%" width="90">
            <template #default="{ row }">
              <span :class="row.pnl_rate >= 0 ? 'up' : 'down'">
                {{ row.pnl_rate >= 0 ? '+' : '' }}{{ (row.pnl_rate * 100).toFixed(2) }}%
              </span>
            </template>
          </el-table-column>
          <el-table-column label="结果" width="70">
            <template #default="{ row }">
              <el-tag :type="row.pnl_rate >= 0 ? 'success' : 'danger'" size="small">
                {{ row.pnl_rate >= 0 ? '盈利' : '亏损' }}
              </el-tag>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </template>
  </template>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { BacktestResult } from '@/api/quant/backtrader'
  import type { RoundTripAnalysisResult } from '@/api/quant/performance'

  const props = defineProps<{
    loading: boolean
    error: string
    data: RoundTripAnalysisResult | null
    result?: BacktestResult | null
    initialCapital: number
  }>()

  interface RoundTripItem {
    symbol: string
    open_date: string
    close_date: string
    holding_days: number
    pnl_rate: number
  }

  const summary = computed(
    () =>
      props.data?.summary ?? {
        round_trip_count: 0,
        win_rate: 0,
        avg_holding_days: 0,
        avg_pnl: 0
      }
  )
  const trips = computed<RoundTripItem[]>(
    () => (props.data?.trips ?? []) as unknown as RoundTripItem[]
  )

  const rtHoldingEl = ref<HTMLDivElement>()
  const rtScatterEl = ref<HTMLDivElement>()

  defineExpose({ rtHoldingEl, rtScatterEl })
</script>
