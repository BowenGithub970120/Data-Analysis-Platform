<template>
  <div class="bh-tab-stack bh-tab-stack--risk">
    <RiskMetricsPanel embedded />

    <!-- 最大回撤阶段 -->
    <div v-if="drawdownPeriods.length" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title"
          ><i class="ri-funds-box-line"></i> 最大回撤阶段
        </span>
      </div>
      <DrawdownChart :points="drawdownChartPoints" />
      <el-table :data="drawdownPeriods" size="small" stripe>
        <el-table-column prop="rank" label="#" width="64" />
        <el-table-column prop="start" label="开" min-width="120" />
        <el-table-column prop="valley" label="谷底" min-width="120" />
        <el-table-column prop="recovery" label="恢复" min-width="120" />
        <el-table-column prop="drawdown" label="回撤" min-width="120">
          <template #default="{ row }"
            ><span class="down">{{ formatPercent(row.drawdown) }}</span></template
          >
        </el-table-column>
        <el-table-column prop="duration" label="持续天数" min-width="100" />
      </el-table>
    </div>

    <!-- 风险延伸指标 -->
    <div v-if="riskExtensionCards.length" class="bh-result-section glass-card">
      <div class="bh-result-section__header">
        <span class="bh-result-section__title"><i class="ri-pulse-line"></i> 风险延伸指标</span>
      </div>
      <div class="bh-extension-grid bh-extension-grid--risk">
        <div v-for="card in riskExtensionCards" :key="card.label" class="bh-extension-card">
          <span>{{ card.label }}</span>
          <strong :class="card.tone">{{ card.value }}</strong>
          <p>{{ card.hint }}</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { PropType } from 'vue'
  import RiskMetricsPanel from '@/components/quant-analysis/RiskMetricsPanel.vue'
  import DrawdownChart from '@/components/quant-analysis/DrawdownChart.vue'

  const _props = defineProps({
    drawdownPeriods: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      type: Array as PropType<any[]>,
      required: true
    },
    drawdownChartPoints: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      type: Array as PropType<any[]>,
      required: true
    },
    riskExtensionCards: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      type: Array as PropType<any[]>,
      required: true
    },
    formatPercent: {
      type: Function as PropType<(v: number) => string>,
      required: true
    }
  })
</script>
