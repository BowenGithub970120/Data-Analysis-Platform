<template>
  <div class="bh-result-section glass-card">
    <div class="bh-result-section__header">
      <span class="bh-result-section__title">
        <i class="ri-stack-line"></i>
        批量回测总览
      </span>
      <div class="bh-result-section__meta">
        <span class="bh-result-meta-tag">{{ batchHeadline.count }} 个标的</span>
        <span class="bh-result-meta-tag">胜率 {{ batchHeadline.positiveRate.toFixed(1) }}%</span>
        <span class="bh-result-meta-tag">最优 {{ batchHeadline.bestSymbol }}</span>
        <span class="bh-result-meta-tag">最弱 {{ batchHeadline.worstSymbol }}</span>
      </div>
    </div>
    <div class="bh-kpi-grid bh-kpi-grid--config">
      <div class="bh-kpi-card bh-kpi-card--primary">
        <div class="bh-kpi-card__label">平均收益</div>
        <div class="bh-kpi-card__value" :class="batchHeadline.avgReturn >= 0 ? 'up' : 'down'">
          {{ formatPercent(batchHeadline.avgReturn) }}
        </div>
      </div>
      <div class="bh-kpi-card">
        <div class="bh-kpi-card__label">收益中位数</div>
        <div class="bh-kpi-card__value" :class="batchHeadline.medianReturn >= 0 ? 'up' : 'down'">
          {{ formatPercent(batchHeadline.medianReturn) }}
        </div>
      </div>
      <div class="bh-kpi-card">
        <div class="bh-kpi-card__label">平均回撤</div>
        <div class="bh-kpi-card__value down">{{ formatPercent(batchHeadline.avgDrawdown) }}</div>
      </div>
      <div class="bh-kpi-card">
        <div class="bh-kpi-card__label">平均夏普</div>
        <div class="bh-kpi-card__value">{{ batchHeadline.avgSharpe.toFixed(2) }}</div>
      </div>
    </div>
    <el-table :data="batchResultList" size="small" stripe>
      <el-table-column prop="stockCode" label="标的" width="120" />
      <el-table-column prop="strategyName" label="策略" min-width="180" />
      <el-table-column prop="totalReturn" label="总收益" width="120">
        <template #default="{ row }">
          <span :class="row.totalReturn >= 0 ? 'up' : 'down'">{{
            formatPercent(row.totalReturn)
          }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="annualReturn" label="年化" width="120">
        <template #default="{ row }">
          <span :class="row.annualReturn >= 0 ? 'up' : 'down'">{{
            formatPercent(row.annualReturn)
          }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="maxDrawdown" label="最大回撤" width="120">
        <template #default="{ row }">
          <span class="down">{{ formatPercent(row.maxDrawdown) }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="sharpeRatio" label="夏普比率" width="100" />
      <el-table-column label="操作" width="120">
        <template #default="{ row }">
          <el-button size="small" text type="primary" @click="$emit('focus-result', (row as any))"
            >查看</el-button
          >
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
  import type { BacktestResult } from '@/types/quant-analysis'

  export interface BatchResultsOverviewProps {
    batchResultList: BacktestResult[]
    batchHeadline: {
      count: number
      avgReturn: number
      medianReturn: number
      avgDrawdown: number
      avgSharpe: number
      positiveRate: number
      bestSymbol: string
      worstSymbol: string
    }
  }

  const props = defineProps<BatchResultsOverviewProps>()

  defineEmits<{
    'focus-result': [row: BacktestResult]
  }>()

  const formatPercent = (value: number): string => {
    return (value * 100).toFixed(2) + '%'
  }
</script>
