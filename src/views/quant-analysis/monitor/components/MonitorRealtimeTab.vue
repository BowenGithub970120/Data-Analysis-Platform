<template>
  <div class="mon-section glass-card">
    <div class="mon-section__header">
      <h2><i class="ri-line-chart-line"></i> 实时指标</h2>
      <div class="mon-actions" style="display: flex; gap: 12px; align-items: center">
        <el-button size="small" @click="loadRealtimeMetrics">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
        <el-switch v-model="autoRefresh" active-text="自动刷新(10s)" />
      </div>
    </div>
    <div class="mon-charts-grid">
      <div ref="cpuChartRef" class="mon-chart-box"></div>
      <div ref="memChartRef" class="mon-chart-box"></div>
      <div ref="diskChartRef" class="mon-chart-box"></div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { onMounted, onUnmounted } from 'vue'
  import { useMonitorRealtime } from '../composables/useMonitorRealtime'

  const {
    cpuChartRef,
    memChartRef,
    diskChartRef,
    autoRefresh,
    loadRealtimeMetrics,
    startAutoRefresh,
    stopAutoRefresh,
    disposeCharts
  } = useMonitorRealtime()

  onMounted(() => {
    loadRealtimeMetrics()
    startAutoRefresh(() => true)
  })

  onUnmounted(() => {
    stopAutoRefresh()
    disposeCharts()
  })
</script>
