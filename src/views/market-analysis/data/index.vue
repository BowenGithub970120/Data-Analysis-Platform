<template>
  <div class="market-data-page art-full-height">
    <ElTabs v-model="activeTab" class="art-tabs" @tab-change="handleTabChange">
      <ElTabPane
        v-for="tab in MARKET_PRICE_TABS"
        :key="tab.name"
        :label="tab.label"
        :name="tab.name"
      >
        <RoujiaosuoTab v-if="tab.name === 'roujiaosuo'" />
        <UnifiedPriceTab v-else-if="tab.name === 'market-price' && marketPriceLoaded" />
        <MooketMacroTab v-else-if="tab.name === 'mooket-macro' && mooketMacroLoaded" />
        <ImportDataTab v-else-if="tab.name === 'import-data' && importDataLoaded" />
        <CiferTab v-else-if="tab.name === 'cifer' && ciferLoaded" />
        <MeatTab v-else-if="tab.name === 'meat' && meatLoaded" />
        <WechatOATab v-else-if="tab.name === 'wechat-oa' && wechatOaLoaded" />
      </ElTabPane>
    </ElTabs>
  </div>
</template>

<script setup lang="ts">
  import { ref } from 'vue'
  import type { TabPaneName } from '@/utils/element'
  import RoujiaosuoTab from './components/RoujiaosuoTab.vue'
  import UnifiedPriceTab from './components/UnifiedPriceTab.vue'
  import MooketMacroTab from './components/MooketMacroTab.vue'
  import ImportDataTab from './components/ImportDataTab.vue'
  import CiferTab from './components/CiferTab.vue'
  import MeatTab from './components/MeatTab.vue'
  import WechatOATab from './components/WechatOATab.vue'
  import { MARKET_PRICE_TABS, type MarketPriceTabName } from '../_shared/market-price-tabs'

  defineOptions({ name: 'MarketData' })

  const activeTab = ref<MarketPriceTabName>('roujiaosuo')
  const marketPriceLoaded = ref(false)
  const mooketMacroLoaded = ref(false)
  const importDataLoaded = ref(false)
  const ciferLoaded = ref(false)
  const meatLoaded = ref(false)
  const wechatOaLoaded = ref(false)

  const handleTabChange = (name: TabPaneName) => {
    if (name === 'market-price') marketPriceLoaded.value = true
    if (name === 'mooket-macro') mooketMacroLoaded.value = true
    if (name === 'import-data') importDataLoaded.value = true
    if (name === 'cifer') ciferLoaded.value = true
    if (name === 'meat') meatLoaded.value = true
    if (name === 'wechat-oa') wechatOaLoaded.value = true
  }

  // 若页面初始直接落在对应 tab（如通过 URL 直接进入），同样触发加载
  if (activeTab.value === 'market-price') marketPriceLoaded.value = true
  if (activeTab.value === 'import-data') importDataLoaded.value = true
  if (activeTab.value === 'cifer') ciferLoaded.value = true
  if (activeTab.value === 'meat') meatLoaded.value = true
  if (activeTab.value === 'mooket-macro') mooketMacroLoaded.value = true
</script>

<style scoped lang="scss">
  .market-data-page {
    display: flex;
    flex-direction: column;
    height: 100%;
    padding: 20px;

    .art-tabs {
      display: flex;
      flex: 1;
      flex-direction: column;

      :deep(.el-tabs__header) {
        margin-bottom: 20px;
      }

      :deep(.el-tabs__content) {
        flex: 1;
        min-height: 0;
        overflow: hidden;
      }

      :deep(.el-tab-pane) {
        display: flex;
        flex-direction: column;
        height: 100%;
      }
    }
  }
</style>
