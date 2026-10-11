<!-- 地图图表组件 - 支持中国地图展示和区域交互 -->
<template>
  <div
    ref="chartRef"
    v-loading="props.loading"
    class="relative w-full"
    :style="{ height: computedHeight }"
  />
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  // 审计#9: 类型错误已修复
  import { echarts, type EChartsCoreOption } from '@/plugins/echarts'
  import { useChart, useChartComponent } from '@/composables'
  import type { MapChartProps } from '@/types/component/chart'
  import chinaMapJson from '@/mock/json/chinaMap.json'

  defineOptions({ name: 'ArtMapChart' })

  // Props 定义
  const props = withDefaults(defineProps<MapChartProps>(), {
    height: '400px',
    loading: false,
    isEmpty: false,
    mapData: () => [],
    selectedRegion: '',
    showLabels: true,
    showScatter: true
  })

  // 定义 emit
  const emit = defineEmits<{
    renderComplete: []
    regionClick: [region: { name: string; adcode: string; level: string }]
  }>()

  // 计算高度
  const computedHeight = computed(() => props.height)

  // 检查是否为空数据
  const checkIsEmpty = () => {
    if (props.isEmpty) return true
    if (!props.mapData?.length && !chinaMapJson) return true
    return false
  }

  // 获取主题相关的样式配置
  const getThemeStyles = () => ({
    borderColor:
      (useChart()!.isDark?.value ?? false) ? 'rgba(255,255,255,0.6)' : 'rgba(147,235,248,1)',
    shadowColor: (useChart()!.isDark?.value ?? false) ? 'rgba(0,0,0,0.8)' : 'rgba(128,217,248,1)',
    labelColor: (useChart()!.isDark?.value ?? false) ? '#fff' : '#333',
    backgroundColor:
      (useChart()!.isDark?.value ?? false) ? 'rgba(0,0,0,0.8)' : 'rgba(255,255,255,0.9)'
  })

  // 根据 geoJson 数据准备地图数据
  const prepareMapData = (geoJson: {
    features: Array<{ properties: Record<string, unknown> }>
  }) => {
    return geoJson.features.map((feature) => ({
      name: feature.properties.name as string,
      value: Math.round(Math.random() * 1000),
      adcode: feature.properties.adcode as string,
      level: feature.properties.level as string,
      selected: false
    }))
  }

  // 生成图表配置
  const generateChartOptions = (): EChartsCoreOption => {
    const themeStyles = getThemeStyles()

    return {
      animation: false,
      tooltip: {
        show: true,
        backgroundColor: themeStyles.backgroundColor,
        borderColor: (useChart()!.isDark?.value ?? false) ? '#333' : '#ddd',
        borderWidth: 1,
        textStyle: {
          color: themeStyles.labelColor
        },
        formatter: ({ data }: { data?: Record<string, unknown> }) => {
          const { name, adcode, level } = data || {}
          return `
            <div style="padding: 8px;">
              <div><strong>名称:</strong> ${name || '未知区域'}</div>
              <div><strong>代码:</strong> ${adcode || '暂无'}</div>
              <div><strong>级别:</strong> ${level || '暂无'}</div>
            </div>
          `
        }
      },
      geo: {
        map: 'china',
        zoom: 1,
        show: true,
        roam: false,
        scaleLimit: {
          min: 0.8,
          max: 3
        },
        layoutSize: '100%',
        emphasis: {
          label: { show: props.showLabels },
          itemStyle: {
            areaColor: 'rgba(82,180,255,0.9)',
            borderColor: getCssVar('--art-gray-900') || '#fff',
            borderWidth: 3
          }
        },
        itemStyle: {
          borderColor: themeStyles.borderColor,
          borderWidth: 2,
          shadowColor: themeStyles.shadowColor,
          shadowOffsetX: 2,
          shadowOffsetY: 15,
          shadowBlur: 15
        }
      },
      series: [
        {
          type: 'map',
          map: 'china',
          aspectScale: 0.75,
          zoom: 1,
          label: {
            show: props.showLabels,
            color: getCssVar('--art-gray-900') || '#fff',
            fontSize: 10
          },
          itemStyle: {
            borderColor: 'rgba(147,235,248,0.8)',
            borderWidth: 2,
            areaColor: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(147,235,248,0.3)' },
                { offset: 1, color: 'rgba(32,120,207,0.9)' }
              ]
            },
            shadowColor: 'rgba(32,120,207,1)',
            shadowOffsetY: 15,
            shadowBlur: 20
          },
          emphasis: {
            label: {
              show: true,
              color: getCssVar('--art-gray-900') || '#fff',
              fontSize: 12
            },
            itemStyle: {
              areaColor: 'rgba(82,180,255,0.9)',
              borderColor: getCssVar('--art-gray-900') || '#fff',
              borderWidth: 3
            }
          },
          select: {
            label: {
              show: true,
              color: getCssVar('--art-gray-900') || '#fff',
              fontWeight: 'bold'
            },
            itemStyle: {
              areaColor: '#4FAEFB',
              borderColor: getCssVar('--art-gray-900') || '#fff',
              borderWidth: 2
            }
          },
          data: props.mapData.length > 0 ? props.mapData : prepareMapData(chinaMapJson)
        },
        // 散点标记配置
        ...(props.showScatter
          ? [
              {
                name: '城市',
                type: 'scatter',
                coordinateSystem: 'geo',
                symbol: 'pin',
                symbolSize: 15,
                label: { show: false },
                itemStyle: {
                  color: '#F99020',
                  shadowBlur: 10,
                  shadowColor: '#333'
                },
                data: [
                  { name: '北京', value: [116.405285, 39.904989, 100] },
                  { name: '上海', value: [121.472644, 31.231706, 100] },
                  { name: '深圳', value: [114.085947, 22.547, 100] }
                ]
              }
            ]
          : [])
      ]
    }
  }

  // 使用图表组件抽象
  const { chartRef, initChart, getChartInstance } = useChartComponent({
    props,
    checkEmpty: checkIsEmpty,
    watchSources: [() => props.mapData, () => props.showLabels, () => props.showScatter],
    onVisible: () => {
      if (!checkIsEmpty()) {
        const chartInstance = getChartInstance()
        if (!chartInstance) {
          initChart(generateChartOptions())
        }
      }
    },
    generateOptions: generateChartOptions
  })

  // 初始化地图
  const initMap = async () => {
    const chartInstance = getChartInstance()
    if (!chartInstance) return

    // 注册地图
    if (!echarts.getMap('china')) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      echarts.registerMap('china', chinaMapJson as any)
    }

    // 设置选项
    const option = generateChartOptions()
    chartInstance.setOption(option)

    // 绑定点击事件
    chartInstance.off('click')
    chartInstance.on('click', handleMapClick)

    emit('renderComplete')
  }

  // 处理地图点击
  const handleMapClick = (params: Record<string, unknown>) => {
    if (params.componentType === 'series') {
      const data = params.data as Record<string, unknown> | undefined
      const regionData = {
        name: params.name as string,
        adcode: (data?.adcode as string) || '',
        level: (data?.level as string) || ''
      }

      // 高亮选中区域
      getChartInstance()?.dispatchAction({
        type: 'select',
        seriesIndex: 0,
        dataIndex: params.dataIndex as number
      })

      emit('regionClick', regionData)
    }
  }

  // 监听数据变化
  watch(
    () => props.mapData,
    () => {
      const chartInstance = getChartInstance()
      if (chartInstance && !checkIsEmpty()) {
        // 注册地图（如果尚未注册）
        if (!echarts.getMap('china')) {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          echarts.registerMap('china', chinaMapJson as any)
        }
        chartInstance.setOption(generateChartOptions())
      }
    },
    { deep: true }
  )

  // 监听主题变化
  watch(
    () => useChart()!.isDark?.value ?? false,
    () => {
      const chartInstance = getChartInstance()
      if (chartInstance && !checkIsEmpty()) {
        chartInstance.setOption(generateChartOptions())
      }
    }
  )

  // 生命周期
  onMounted(() => {
    nextTick(() => {
      if (!checkIsEmpty()) {
        initMap()
      }
    })
  })
</script>
