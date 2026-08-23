<!-- 地图图表卡片 -->
<template>
  <div class="art-card relative overflow-hidden p-4" :style="{ height }">
    <div v-if="title" class="mb-4">
      <h3 class="text-lg font-medium">{{ title }}</h3>
    </div>
    <ArtMapChart
      :height="chartHeight"
      :map-data="mapData"
      :show-labels="showLabels"
      :show-scatter="showScatter"
      @region-click="handleRegionClick"
    />
  </div>
</template>

<script setup lang="ts">
  import ArtMapChart from '@/components/core/charts/art-map-chart/index.vue'

  defineOptions({ name: 'ArtMapChartCard' })

  interface Props {
    /** 卡片标题 */
    title?: string
    /** 卡片高度 */
    height?: string
    /** 图表高度 */
    chartHeight?: string
    /** 地图数据 */
    mapData?: Array<{
      name: string
      value: number
      adcode?: string
      level?: string
    }>
    /** 是否显示标签 */
    showLabels?: boolean
    /** 是否显示散点 */
    showScatter?: boolean
  }

  const _props = withDefaults(defineProps<Props>(), {
    height: '500px',
    chartHeight: 'calc(100% - 40px)',
    mapData: () => [],
    showLabels: true,
    showScatter: true,
    title: ''
  })

  // 定义 emit
  const emit = defineEmits<{
    regionClick: [region: { name: string; adcode: string; level: string }]
  }>()

  // 处理区域点击
  const handleRegionClick = (region: { name: string; adcode: string; level: string }) => {
    emit('regionClick', region)
  }
</script>
