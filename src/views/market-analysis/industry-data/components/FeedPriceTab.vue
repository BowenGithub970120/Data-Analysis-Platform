<template>
  <div class="feed-price-tab">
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
      <!-- 玉米期货走势图 -->
      <ChartTableCard
        title="玉米期货走势"
        :option="cornChartOption"
        :loading="loading"
        :error="error"
        height="380px"
        @retry="fetchAll"
      />

      <!-- 豆粕期货走势图 -->
      <ChartTableCard
        title="豆粕期货走势"
        :option="soybeanChartOption"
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
  import { useFeedPrice } from '../composables/useFeedPrice'

  defineOptions({ name: 'FeedPriceTab' })

  const {
    loading,
    error,
    cornChartOption,
    soybeanChartOption,
    fetchAll
  } = useFeedPrice()

  onMounted(() => {
    fetchAll()
  })
</script>

<style scoped lang="scss">
  .feed-price-tab {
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
