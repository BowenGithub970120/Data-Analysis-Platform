<script setup lang="ts">
  // @ts-nocheck
  /**
   * CountryModelSelector — 分国模型选择器
   *
   * 在设置面板中展示9国各自的模型模式选择 + 高级配置入口。
   * 不修改现有设置面板逻辑，作为独立组件插入。
   */
  import { computed } from 'vue'
  import { QuestionFilled } from '@element-plus/icons-vue'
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

  // 是否启用分国预测
  const enabled = computed({
    get: () => Object.keys(store.countryModels).length > 0,
    set: (val: boolean) => {
      if (val) {
        // 初始化为全部9国 auto
        const init: Record<string, { model_mode: string }> = {}
        for (const c of COUNTRIES) {
          init[c.key] = { model_mode: 'auto' }
        }
        store.countryModels = init
      } else {
        store.countryModels = {}
      }
    }
  })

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
      <div class="flex items-center gap-2">
        <el-switch v-model="enabled" size="small" />
        <span class="text-sm font-medium">分国预测</span>
        <el-tooltip content="系统对9国分别独立预测并加总，作为唯一预测方法。关闭后使用默认auto配置">
          <el-icon class="text-gray-400 cursor-help"><QuestionFilled /></el-icon>
        </el-tooltip>
      </div>
      <span v-if="enabled" class="text-xs text-gray-400">
        共 {{ COUNTRIES.length }} 国 · 加总预测
      </span>
    </div>

    <Transition name="el-zoom-in-top">
      <div v-if="enabled" class="country-grid">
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
    </Transition>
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
    align-items: center;
    justify-content: space-between;
    gap: 2px;
  }

  .country-controls {
    display: flex;
    align-items: center;
    gap: 2px;
  }

  .country-label {
    font-size: 12px;
    color: var(--el-text-color-regular);
    white-space: nowrap;
  }
</style>
