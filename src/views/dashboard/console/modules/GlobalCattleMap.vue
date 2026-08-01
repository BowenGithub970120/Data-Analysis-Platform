<template>
  <div class="cattle-map-card console-card">
    <div class="console-card__header">
      <span class="console-card__title">全球肉牛产业地图</span>
      <span class="console-card__desc">气泡大小 = 产量 · 点击跳转详情</span>
    </div>
    <div ref="mapContainerRef" class="cattle-map-card__chart" />
    <div v-if="!mapRegistered" class="cattle-map-card__fallback">
      <ElEmpty description="地图资源加载中..." :image-size="60" />
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: 'GlobalCattleMap' })

  import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { useRouter } from 'vue-router'
  import { echarts } from '@/plugins/echarts'
  import type { MapBubbleData } from '../types'

  const props = defineProps<{
    mapData: MapBubbleData[]
  }>()

  const router = useRouter()
  const mapContainerRef = ref<HTMLElement>()
  const mapRegistered = ref(false)
  let chart: echarts.ECharts | null = null
  let resizeObserver: ResizeObserver | null = null

  async function registerWorldMap() {
    if (mapRegistered.value) return
    try {
      // 阿里云 DataV GeoJSON（国内 CDN 稳定，无 CORS）
      const resp = await fetch('https://geo.datav.aliyun.com/areas_v3/bound/100000_full.json')
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const geoJson = await resp.json()
      echarts.registerMap('world', geoJson)
      mapRegistered.value = true
    } catch {
      try {
        // 回退：echarts assets CDN
        const resp2 = await fetch('https://assets.echarts.apache.org/asset/map/json/world.json')
        if (!resp2.ok) throw new Error(`HTTP ${resp2.status}`)
        const geoJson = await resp2.json()
        echarts.registerMap('world', geoJson)
        mapRegistered.value = true
      } catch {
        console.error('[GlobalCattleMap] Failed to load world map')
      }
    }
  }

  function getCssVar(name: string, fallback: string): string {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  }

  function buildScatterData() {
    return props.mapData
      .filter((d) => d.production !== null)
      .map((d) => ({
        name: d.country_cn,
        value: [d.lng, d.lat, d.production],
        country_id: d.country_id,
        production: d.production
      }))
  }

  function getChartOption() {
    const scatterData = buildScatterData()
    const isDark = document.documentElement.classList.contains('dark')
    // 柔和的地图区域色调
    const areaColor = getCssVar('--el-bg-color-page', isDark ? '#1c2028' : '#eef2f8')
    const borderColor = getCssVar('--default-border', isDark ? '#2c323c' : '#cdd5e0')
    const textColor = getCssVar('--text-secondary', isDark ? '#a3a6ad' : '#909399')
    const textMuted = getCssVar('--text-muted', isDark ? '#6b7280' : '#a0a4ab')
    const primaryColor = getCssVar('--art-primary', '#5B8DEF')
    const tooltipBg = getCssVar('--default-box-color', isDark ? '#161618' : '#fff')
    const tooltipBorder = getCssVar('--default-border', '#e4e7ed')
    const tooltipText = getCssVar('--text-primary', isDark ? '#e3e3e8' : '#303133')

    // 计算产量范围，用于 visualMap 配色
    const productions = scatterData.map((d) => d.production).filter((v) => v != null) as number[]
    const minProd = productions.length ? Math.min(...productions) : 0
    const maxProd = productions.length ? Math.max(...productions) : 1

    // 计算排名映射
    const sortedByProd = [...scatterData].sort((a, b) => (b.production ?? 0) - (a.production ?? 0))
    const rankMap = new Map<string, number>()
    sortedByProd.forEach((d, i) => rankMap.set(d.name, i + 1))

    // 从浅到深的配色梯度
    const colorStops = isDark
      ? ['#1e3a5f', '#2b6cb0', '#3b82f6', '#60a5fa', '#93c5fd']
      : ['#dbeafe', '#93c5fd', '#3b82f6', '#1d4ed8', '#1e3a8a']

    return {
      tooltip: {
        trigger: 'item',
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        borderWidth: 1,
        padding: [10, 14],
        textStyle: { color: tooltipText, fontSize: 12 },
        extraCssText: 'box-shadow: 0 4px 16px rgba(0,0,0,0.12); border-radius: 8px;',
        formatter: (params: any) => {
          const d = params.data
          if (!d) return params.name
          const rank = rankMap.get(d.name) || '-'
          return `
            <div style="font-weight:700;font-size:13px;margin-bottom:6px;color:${tooltipText};">${d.name}</div>
            <div style="display:flex;align-items:center;gap:6px;color:${textMuted};font-size:12px;">
              <span>产量</span>
              <span style="font-weight:600;color:${tooltipText};">${d.production} 百万吨</span>
            </div>
            <div style="display:flex;align-items:center;gap:6px;color:${textMuted};font-size:12px;margin-top:2px;">
              <span>排名</span>
              <span style="font-weight:600;color:${primaryColor};">第 ${rank} 位</span>
            </div>
          `
        }
      },
      visualMap: {
        type: 'continuous',
        min: minProd,
        max: maxProd,
        text: ['高', '低'],
        realtime: false,
        calculable: true,
        inRange: { color: colorStops },
        textStyle: { color: textMuted, fontSize: 11 },
        itemWidth: 12,
        itemHeight: 70,
        left: 10,
        bottom: 10
      },
      geo: {
        map: 'world',
        roam: false,
        silent: false,
        zoom: 1.2,
        center: [0, 20],
        itemStyle: {
          areaColor,
          borderColor,
          borderWidth: 0.5
        },
        emphasis: {
          itemStyle: { areaColor: isDark ? '#283447' : '#dbeafe' },
          label: { show: false }
        }
      },
      series: [
        {
          name: '产牛国',
          type: 'effectScatter',
          coordinateSystem: 'geo',
          data: scatterData,
          symbolSize: (val: number[]) => Math.max(10, Math.sqrt(val[2]) * 4.5),
          rippleEffect: {
            brushType: 'stroke',
            scale: 3.5,
            period: 4
          },
          showEffectOn: 'render',
          itemStyle: {
            opacity: 0.85,
            borderColor: '#fff',
            borderWidth: 1.5,
            shadowBlur: 10,
            shadowColor: 'rgba(59,130,246,0.4)'
          },
          emphasis: {
            scale: 1.4,
            itemStyle: { opacity: 1, shadowBlur: 20 }
          },
          zlevel: 2
        }
      ]
    }
  }

  function initChart() {
    if (!mapContainerRef.value || !mapRegistered.value) return
    chart = echarts.init(mapContainerRef.value)
    chart.setOption(getChartOption())

    chart.on('click', (params: any) => {
      if (params.data?.country_id) {
        router.push({
          path: '/market-analysis/cattle-global',
          query: { tab: params.data.country_id }
        })
      }
    })

    resizeObserver = new ResizeObserver(() => chart?.resize())
    resizeObserver.observe(mapContainerRef.value)
  }

  watch(
    () => props.mapData,
    () => {
      if (chart) chart.setOption(getChartOption(), true)
    },
    { deep: true }
  )

  onMounted(async () => {
    await registerWorldMap()
    await nextTick()
    initChart()
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    chart?.dispose()
    chart = null
  })
</script>

<style lang="scss" scoped>
  .cattle-map-card {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__chart {
      flex: 1;
      width: 100%;
      min-height: 220px;
    }

    &__fallback {
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
    }
  }
</style>
