<!--
  FuturesSection — 美国期货市场子页

  K线图（品种选择器）+ 价差分析（双品种对比）。
  约 80 行，通过 composable 提供数据和图表 option。
-->
<template>
  <div class="futures-section glass-card">
    <!-- 加载/错误状态 -->
    <div v-if="loading" class="loading-state">
      <el-skeleton :rows="6" animated />
    </div>
    <div v-else-if="error" class="error-state">
      <el-alert :title="error" type="error" show-icon :closable="false" />
      <el-button type="primary" size="small" @click="fetchFuturesData">重试</el-button>
    </div>

    <template v-else>
      <!-- 品种选择器 -->
      <div class="selector-row">
        <span class="label">品种：</span>
        <el-select v-model="selectedSymbol" size="small" style="width: 180px">
          <el-option
            v-for="sym in availableSymbols"
            :key="sym"
            :label="getSymbolName(sym)"
            :value="sym"
          />
        </el-select>
      </div>

      <!-- K线图 -->
      <FuturesKlineChart :option="klineOption" :loading="loading" />

      <!-- 价差分析 -->
      <div class="spread-header">
        <span class="label">价差分析：</span>
        <el-select v-model="spreadSymbol1" size="small" style="width: 140px">
          <el-option v-for="sym in availableSymbols" :key="sym" :label="getSymbolName(sym)" :value="sym" />
        </el-select>
        <span class="vs">-</span>
        <el-select v-model="spreadSymbol2" size="small" style="width: 140px">
          <el-option v-for="sym in availableSymbols" :key="sym" :label="getSymbolName(sym)" :value="sym" />
        </el-select>
      </div>

      <FuturesSpreadChart :option="spreadOption" />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { onMounted } from 'vue'
  import { useFuturesCharts } from '@/views/market-analysis/cattle-global/composables/use-futures-charts'
  import { getSymbolName } from '@/utils/cattle-global/futures-formatter'
  import FuturesKlineChart from './FuturesKlineChart.vue'
  import FuturesSpreadChart from './FuturesSpreadChart.vue'

  defineOptions({ name: 'FuturesSection' })

  const {
    loading, error,
    selectedSymbol, spreadSymbol1, spreadSymbol2,
    availableSymbols, klineOption, spreadOption,
    fetchFuturesData,
  } = useFuturesCharts()

  onMounted(() => {
    fetchFuturesData()
  })
</script>

<style scoped lang="scss">
  .futures-section {
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .selector-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .spread-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-top: 8px;

    .vs {
      color: var(--art-text-secondary);
      font-weight: 600;
    }
  }

  .label {
    font-size: 13px;
    color: var(--art-text-secondary);
    white-space: nowrap;
  }

  .loading-state,
  .error-state {
    padding: 24px;
    text-align: center;
  }

  .error-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
  }
</style>
