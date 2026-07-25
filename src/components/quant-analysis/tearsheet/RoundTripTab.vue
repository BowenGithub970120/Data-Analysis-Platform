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
          <div class="tsp-risk-kpi__value">{{ data.summary.round_trip_count }}</div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">胜率</div>
          <div class="tsp-risk-kpi__value" :class="data.summary.win_rate >= 0.5 ? 'up' : 'down'">
            {{ (data.summary.win_rate * 100).toFixed(1) }}%
          </div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">平均持仓天数</div>
          <div class="tsp-risk-kpi__value">{{ data.summary.avg_holding_days.toFixed(1) }}天</div>
        </div>
        <div class="tsp-risk-kpi">
          <div class="tsp-risk-kpi__label">平均盈亏</div>
          <div class="tsp-risk-kpi__value" :class="data.summary.avg_pnl >= 0 ? 'up' : 'down'">
            {{ data.summary.avg_pnl >= 0 ? '+' : '' }}{{ (data.summary.avg_pnl * 100).toFixed(2) }}%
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
      <div v-if="data.trips?.length" class="tsp-drawdown-table">
        <div class="tsp-chart-title"
          >交易闭环明细（前 {{ Math.min(50, data.trips.length) }} 条）</div
        >
        <el-table :data="data.trips.slice(0, 50)" size="small" stripe style="font-size: 12px">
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
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  import { ref } from 'vue'
  import type { BacktestResult } from '@/types'

  defineProps<{
    loading: boolean
    error: string
    data: Record<string, unknown> | null
    result: BacktestResult
    initialCapital: number
  }>()

  const rtHoldingEl = ref<HTMLDivElement>()
  const rtScatterEl = ref<HTMLDivElement>()

  defineExpose({ rtHoldingEl, rtScatterEl })
</script>
