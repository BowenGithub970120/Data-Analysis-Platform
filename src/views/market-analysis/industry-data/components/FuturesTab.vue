<template>
  <div class="futures-tab">
    <!-- 错误状态 -->
    <ElAlert
      v-if="error"
      type="error"
      :title="error"
      show-icon
      closable
      class="mb-4"
      @close="error = undefined"
    />

    <!-- 内容区域 -->
    <div class="tab-content-grid">
      <!-- CME 活牛期货 K线图 -->
      <ChartTableCard
        title="CME 活牛期货"
        :option="cmeChartOption"
        :loading="loading"
        :error="error"
        height="400px"
        @retry="fetchAll"
      />

      <!-- B3 活牛期货 K线图 -->
      <ChartTableCard
        title="B3 活牛期货"
        :option="b3ChartOption"
        :loading="loading"
        :error="error"
        height="400px"
        @retry="fetchAll"
      />
    </div>

    <!-- 价差分析图（全宽） -->
    <div class="mt-5">
      <ChartTableCard
        title="CME × B3 价差对比"
        :option="spreadChartOption"
        :loading="loading"
        :error="error"
        height="380px"
        @retry="fetchAll"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { onMounted } from 'vue'
  // PR-3 (A5): 直接 import _shared/ChartTableCard，跳过 compat 壳
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { useFutures } from '../composables/useFutures'

  defineOptions({ name: 'FuturesTab' })

  const {
    loading,
    error,
    cmeChartOption,
    b3ChartOption,
    spreadChartOption,
    fetchAll
  } = useFutures()

  onMounted(() => {
    fetchAll()
  })
</script>

<style scoped lang="scss">
  .futures-tab {
    display: flex;
    flex-direction: column;
    flex: 1;
    min-height: 0;
    overflow-y: auto;
  }

  .tab-content-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;

    @media (max-width: 1023px) {
      grid-template-columns: 1fr;
    }
  }
</style>
