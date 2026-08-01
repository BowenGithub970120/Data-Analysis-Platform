<!--
  FuturesSection — 美国期货市场子页

  拆为两个独立图表：
  - K线图（品种选择器 + candlestick + 成交量）
  - 价差分析（双品种对比折线 + 价差柱状图）
  通过 composable 提供数据和图表 option。
-->
<template>
  <div class="futures-section-content" style="display: contents">
    <!-- 加载/错误状态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="6" animated />
    </div>
    <div v-else-if="error" class="section-error">
      <el-alert :title="error" type="error" show-icon :closable="false" />
      <el-button type="primary" size="small" @click="fetchFuturesData">重试</el-button>
    </div>

    <template v-else>
      <!-- 图1：K线图（品种选择器） -->
      <ChartTableCard
        title="期货 K 线图"
        :meta="{
          frequency: '日度',
          source: 'Yahoo Finance / Grain Futures',
          unit: 'USD',
          updateFrequency: '每日（交易日），日终更新'
        }"
        :option="klineOption"
        height="480px"
        :hide-interpretation="true"
      >
        <template #title-extra>
          <div class="selector-inline">
            <span class="selector-label">品种：</span>
            <el-select v-model="selectedSymbol" size="small" style="width: 160px">
              <el-option
                v-for="sym in availableSymbols"
                :key="sym"
                :label="getSymbolName(sym)"
                :value="sym"
              />
            </el-select>
          </div>
        </template>
      </ChartTableCard>

      <!-- 图2：价差分析（双品种对比） -->
      <ChartTableCard
        title="期货价差分析"
        :meta="{
          frequency: '日度',
          source: 'Yahoo Finance / Grain Futures',
          unit: 'USD',
          updateFrequency: '每日（交易日），日终更新'
        }"
        :option="spreadOption"
        height="420px"
        :hide-interpretation="true"
      >
        <template #title-extra>
          <div class="selector-inline">
            <span class="selector-label">价差分析：</span>
            <el-select v-model="spreadSymbol1" size="small" style="width: 140px">
              <el-option
                v-for="sym in availableSymbols"
                :key="sym"
                :label="getSymbolName(sym)"
                :value="sym"
              />
            </el-select>
            <span class="vs-sep">-</span>
            <el-select v-model="spreadSymbol2" size="small" style="width: 140px">
              <el-option
                v-for="sym in availableSymbols"
                :key="sym"
                :label="getSymbolName(sym)"
                :value="sym"
              />
            </el-select>
          </div>
        </template>
      </ChartTableCard>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { onMounted } from 'vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { useFuturesCharts } from '@/views/market-analysis/cattle-global/composables/use-futures-charts'
  import { getSymbolName } from '@/utils/cattle-global/futures-formatter'

  defineOptions({ name: 'FuturesSection' })

  const {
    loading,
    error,
    selectedSymbol,
    spreadSymbol1,
    spreadSymbol2,
    availableSymbols,
    klineOption,
    spreadOption,
    fetchFuturesData
  } = useFuturesCharts()

  onMounted(() => {
    fetchFuturesData()
  })
</script>

<style scoped lang="scss">
  .section-loading,
  .section-error {
    padding: 24px;
    text-align: center;
  }

  .section-error {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
  }

  .selector-inline {
    display: flex;
    gap: 6px;
    align-items: center;
  }

  .selector-label {
    font-size: 12px;
    color: var(--text-secondary, #7987a1);
    white-space: nowrap;
  }

  .vs-sep {
    margin: 0 2px;
    font-weight: 600;
    color: var(--text-secondary, #7987a1);
  }
</style>
