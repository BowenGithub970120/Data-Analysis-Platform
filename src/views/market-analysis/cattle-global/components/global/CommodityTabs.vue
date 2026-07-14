<template>
  <div v-if="hasCattle" class="bs-commodity-tabs">
    <button
      class="bs-commodity-tab"
      :class="{ 'bs-commodity-tab--active': activeCommodity === 'beef' }"
      @click="$emit('update:activeCommodity', 'beef')"
    >
      牛肉及小牛肉
    </button>
    <button
      class="bs-commodity-tab"
      :class="{ 'bs-commodity-tab--active': activeCommodity === 'cattle' }"
      @click="$emit('update:activeCommodity', 'cattle')"
    >
      活牛及小牛
    </button>
    <button
      v-if="isUSA"
      class="bs-commodity-tab"
      :class="{ 'bs-commodity-tab--active': activeCommodity === 'usda_market' }"
      @click="$emit('update:activeCommodity', 'usda_market')"
    >
      USDA 市场价格
    </button>
    <button
      v-if="isChina"
      class="bs-commodity-tab"
      :class="{ 'bs-commodity-tab--active': activeCommodity === 'cost_benefit' }"
      @click="$emit('update:activeCommodity', 'cost_benefit')"
    >
      成本收益
    </button>
  </div>
</template>

<script setup lang="ts">
  /**
   * CommodityTabs
   * =============
   * 商品切换 Tab 按钮组（牛肉/活牛/USDA市场价格/成本收益）。
   * 从 BalanceSheetSection 中拆分出来，保持 Tab 切换逻辑独立。
   */

  export type CommodityTab = 'beef' | 'cattle' | 'usda_market' | 'cost_benefit'

  interface Props {
    /** 当前激活的商品 Tab */
    activeCommodity: CommodityTab
    /** 是否显示 Tab（有活牛数据时才显示） */
    hasCattle: boolean
    /** 是否为美国（控制 USDA 市场价格 Tab 显隐） */
    isUSA: boolean
    /** 是否为中国（控制成本收益 Tab 显隐） */
    isChina: boolean
  }

  defineProps<Props>()

  defineEmits<{
    'update:activeCommodity': [value: CommodityTab]
  }>()
</script>

<style scoped lang="scss">
  .bs-commodity-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    padding: 0 16px 4px;
    border-bottom: 1px solid var(--default-border, #e2e8f0);
  }

  .bs-commodity-tab {
    display: inline-flex;
    align-items: center;
    padding: 6px 12px;
    font-size: 13px;
    color: var(--text-secondary, #64748b);
    cursor: pointer;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    transition: all 0.15s;

    &:hover {
      color: var(--art-primary, #5b8def);
    }

    &--active {
      font-weight: 600;
      color: var(--art-primary, #5b8def);
      border-bottom-color: var(--art-primary, #5b8def);
    }
  }
</style>
