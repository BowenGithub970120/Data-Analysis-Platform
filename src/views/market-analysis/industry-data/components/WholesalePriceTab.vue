<template>
  <div class="wholesale-price-tab">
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

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <div class="filter-bar__filters">
        <ElSelect
          v-model="selectedMarket"
          placeholder="全部市场"
          clearable
          size="small"
          style="width: 200px"
        >
          <ElOption
            v-for="opt in marketOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </ElSelect>
        <ElSelect
          v-model="selectedProduct"
          placeholder="全部产品"
          clearable
          size="small"
          style="width: 200px"
        >
          <ElOption
            v-for="opt in productOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </ElSelect>
      </div>
      <ElTag v-if="filteredData.length" size="small" type="info">
        共 {{ filteredData.length }} 条
      </ElTag>
    </div>

    <!-- 走势图 -->
    <ChartTableCard
      title="国内批发市场牛肉价格周度走势"
      :option="chartOption"
      :loading="loading"
      :error="error"
      height="420px"
      @retry="fetchData"
    />
  </div>
</template>

<script setup lang="ts">
  import { onMounted } from 'vue'
  // PR-3 (A5): 直接 import _shared/ChartTableCard，跳过 compat 壳
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { useWholesalePrice } from '../composables/useWholesalePrice'

  defineOptions({ name: 'WholesalePriceTab' })

  const {
    loading,
    error,
    chartOption,
    marketOptions,
    productOptions,
    selectedMarket,
    selectedProduct,
    filteredData,
    fetchData
  } = useWholesalePrice()

  onMounted(() => {
    fetchData()
  })
</script>

<style scoped lang="scss">
  .wholesale-price-tab {
    display: flex;
    flex-direction: column;
    flex: 1;
    min-height: 0;
    overflow-y: auto;
  }

  .filter-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 16px;
    flex-wrap: wrap;

    &__filters {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
  }
</style>
