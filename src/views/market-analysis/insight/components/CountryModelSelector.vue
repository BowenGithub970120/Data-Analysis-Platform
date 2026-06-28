<script setup lang="ts">
  /**
   * CountryModelSelector — 分国模型选择器
   *
   * 9国各自独立预测加总，作为唯一预测方法。
   */
  import { useMarketInsightStore } from '@/store/modules/market-insight/main'
  import CountryModelConfigPopover from './CountryModelConfigPopover.vue'

  const store = useMarketInsightStore()

  // 9国列表（与后端 BOTTOM_UP_COUNTRIES 对齐）
  const COUNTRIES = [
    { key: 'brazil', label: '巴西' },
    { key: 'argentina', label: '阿根廷' },
    { key: 'uruguay', label: '乌拉圭' },
    { key: 'australia', label: '澳大利亚' },
    { key: 'new_zealand', label: '新西兰' },
    { key: 'usa', label: '美国' },
    { key: 'chile', label: '智利' },
    { key: 'bolivia', label: '玻利维亚' },
    { key: 'other_countries', label: '其他国家' }
  ] as const

  const MODEL_MODES = [
    { value: 'auto', label: '自动' },
    { value: 'recommended', label: '推荐' },
    { value: 'lightweight', label: '轻量' }
  ] as const

  function getCountryMode(key: string): string {
    return store.countryModels[key]?.model_mode || 'auto'
  }

  function setCountryMode(key: string, mode: string) {
    const current = store.countryModels[key] || {}
    store.countryModels = {
      ...store.countryModels,
      [key]: { ...current, model_mode: mode }
    }
  }
</script>

<template>
  <div class="country-model-selector">
    <div class="flex items-center justify-between mb-3">
      <span class="text-xs text-gray-400"> 共 {{ COUNTRIES.length }} 国 · 独立预测加总 </span>
    </div>

    <div class="country-grid">
      <div v-for="country in COUNTRIES" :key="country.key" class="country-item">
        <span class="country-label">{{ country.label }}</span>
        <div class="country-controls">
          <el-select
            :model-value="getCountryMode(country.key)"
            size="small"
            style="width: 72px"
            @update:model-value="(v: string) => setCountryMode(country.key, v)"
          >
            <el-option
              v-for="mode in MODEL_MODES"
              :key="mode.value"
              :label="mode.label"
              :value="mode.value"
            />
          </el-select>
          <CountryModelConfigPopover :country-key="country.key" :country-label="country.label" />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
  .country-model-selector {
    padding: 8px 0;
  }

  .country-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px 12px;
  }

  .country-item {
    display: flex;
    gap: 2px;
    align-items: center;
    justify-content: space-between;
  }

  .country-controls {
    display: flex;
    gap: 2px;
    align-items: center;
  }

  .country-label {
    font-size: 12px;
    color: var(--el-text-color-regular);
    white-space: nowrap;
  }
</style>
