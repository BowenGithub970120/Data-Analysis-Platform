<!--
  PastureNdviGeeSection — GEE 卫星 NDVI 植被指数

  独立数据源：通过 usePastureHealth composable 调用 /gee-ndvi/* API
  展示：区域选择器 + NDVI 趋势折线图 + 汇总卡片

  注意：区别于 PastureNdviSection（后者消费 pasture_ndvi 表数据
  即土壤蒸散指标），本组件展示 GEE 卫星反演的归一化植被指数(NDVI)。
-->
<template>
  <div v-if="loading" class="pndvi-loading">
    <el-icon class="is-loading"><i class="el-icon-loading" /></el-icon>
    加载 GEE NDVI 数据...
  </div>

  <div v-else-if="error" class="pndvi-error">
    <el-alert :title="error" type="error" :closable="false" show-icon />
  </div>

  <ChartTableCard
    v-if="ndviChartOption"
    height="380px"
    :option="ndviChartOption"
    :loading="false"
    :meta="currentMetricMeta"
    title="卫星多维环境指标"
    badge="GEE NDVI"
  >
    <template #title-extra>
      <div class="gee-controls">
        <el-select
          v-model="selectedRegion"
          placeholder="选择牧区"
          size="small"
          style="width: 180px"
          @change="onRegionChange"
        >
          <el-option v-for="r in regions" :key="r.value" :label="r.label" :value="r.value" />
        </el-select>
        <el-select
          v-model="selectedMetric"
          placeholder="选择指标"
          size="small"
          style="width: 140px; margin-left: 8px"
          @change="onMetricChange"
        >
          <el-option
            v-for="(meta, key) in geeMetricMeta"
            :key="key"
            :label="meta.label"
            :value="key"
          />
        </el-select>
      </div>
    </template>
  </ChartTableCard>
</template>

<script setup lang="ts">
  import { computed, onMounted, ref } from 'vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { usePastureHealth } from '../../composables/use-pasture-health'

  defineOptions({ name: 'PastureNdviGeeSection' })

  const {
    loading,
    error,
    ndviChartOption,
    selectedRegion,
    selectedGeeMetric,
    geeMetricMeta,
    fetchAll,
    selectRegion
  } = usePastureHealth()

  const selectedMetric = ref(selectedGeeMetric.value)

  const currentMetricMeta = computed(() => {
    const meta = geeMetricMeta[selectedMetric.value]
    return {
      frequency: '每日',
      source: 'NASA POWER (MODIS代理)',
      unit: meta?.unit || '0-1',
      updateFrequency: '每日（次日更新）'
    }
  })

  const regions = [
    { value: 'brazil_cerrado', label: '巴西塞拉多' },
    { value: 'argentina_pampas', label: '阿根廷潘帕斯' },
    { value: 'australia_qld', label: '澳大利亚昆士兰' },
    { value: 'australia_nsw', label: '澳大利亚新南威尔士' },
    { value: 'us_central', label: '美国中部平原' },
    { value: 'uruguay', label: '乌拉圭' },
    { value: 'paraguay', label: '巴拉圭' },
    { value: 'europe_france', label: '欧洲法国' }
  ]

  function onRegionChange(region: string) {
    selectRegion(region)
  }

  function onMetricChange(metric: string) {
    selectedGeeMetric.value = metric as typeof selectedGeeMetric.value
  }

  onMounted(() => {
    fetchAll()
  })
</script>

<style scoped lang="scss">
  .pndvi-loading,
  .pndvi-error {
    padding: 24px;
    text-align: center;
    color: var(--text-secondary);
  }

  .gee-controls {
    display: flex;
    align-items: center;
    gap: 8px;
  }
</style>
