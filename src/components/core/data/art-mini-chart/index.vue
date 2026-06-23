<!--
  ArtMiniChart - 缩略分时图组件
  用于展示小型趋势线图，不带坐标轴，用于卡片内嵌展示

  使用示例:
    <ArtMiniChart :data="[100, 102, 98, 105, 103]" />
    <ArtMiniChart :data="priceHistory" :color="trendColor" height="40px" />
    <ArtMiniChart :data="data" :show-area="true" :gradient="true" />
-->
<template>
  <div
    class="art-mini-chart inline-block relative overflow-hidden"
    :class="[containerClass]"
    :style="containerStyle"
    role="img"
    :aria-label="ariaLabel"
  >
    <!-- SVG 趋势线 -->
    <svg :width="width" :height="height" class="mini-chart-svg" :class="svgClass">
      <!-- 渐变定义 -->
      <defs>
        <linearGradient :id="gradientId" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" :stop-color="lineColor" stop-opacity="0.3" />
          <stop offset="100%" :stop-color="lineColor" stop-opacity="0" />
        </linearGradient>
      </defs>

      <!-- 面积填充 -->
      <path
        v-if="showArea && areaPath"
        :d="areaPath"
        :fill="`url(#${gradientId})`"
        class="chart-area"
      />

      <!-- 趋势线 -->
      <path
        v-if="linePath"
        :d="linePath"
        fill="none"
        :stroke="lineColor"
        :stroke-width="strokeWidth"
        stroke-linecap="round"
        stroke-linejoin="round"
        class="chart-line"
        :class="{ 'chart-line--animated': animated }"
      />

      <!-- 端点 -->
      <circle
        v-if="showDot"
        :cx="lastPoint?.x || 0"
        :cy="lastPoint?.y || 0"
        :r="dotRadius"
        :fill="lineColor"
        class="chart-dot"
      />

      <!-- 高低点标记 -->
      <g v-if="showHighLow">
        <!-- 最高点 -->
        <circle
          v-if="highPoint"
          :cx="highPoint.x"
          :cy="highPoint.y"
          :r="3"
          fill="none"
          :stroke="lineColor"
          stroke-width="1"
        />
        <!-- 最低点 -->
        <circle
          v-if="lowPoint"
          :cx="lowPoint.x"
          :cy="lowPoint.y"
          :r="3"
          fill="none"
          :stroke="lineColor"
          stroke-width="1"
        />
      </g>
    </svg>

    <!-- 当前值标签 -->
    <div
      v-if="showValue && lastValue !== undefined"
      class="current-value absolute font-mono text-[10px] font-medium px-1 py-0.5 rounded"
      :class="valueClass"
      :style="valueStyle"
    >
      {{ formattedValue }}
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'

  defineOptions({ name: 'ArtMiniChart' })

  interface Props {
    /** 数据数组 */
    data: number[]
    /** 线条颜色，默认根据趋势自动判断 */
    color?: string
    /** 高度 */
    height?: number | string
    /** 宽度 */
    width?: number | string
    /** 是否显示面积填充 */
    showArea?: boolean
    /** 是否显示端点 */
    showDot?: boolean
    /** 是否显示最高最低点 */
    showHighLow?: boolean
    /** 是否显示当前值 */
    showValue?: boolean
    /** 是否启用动画 */
    animated?: boolean
    /** 边框圆角 */
    rounded?: boolean
  }

  const props = withDefaults(defineProps<Props>(), {
    color: '',
    height: 32,
    width: 80,
    showArea: true,
    showDot: true,
    showHighLow: false,
    showValue: false,
    animated: true,
    rounded: false
  })

  // 生成唯一 ID
  const gradientId = ref(`mini-chart-gradient-${Math.random().toString(36).substr(2, 9)}`)

  // 计算趋势
  const trend = computed(() => {
    if (props.data.length < 2) return 'neutral'
    const first = props.data[0]
    const last = props.data[props.data.length - 1]
    if (last > first) return 'up'
    if (last < first) return 'down'
    return 'neutral'
  })

  // 线条颜色
  const lineColor = computed(() => {
    if (props.color) return props.color
    if (trend.value === 'up') return '#10b981' // profit
    if (trend.value === 'down') return '#ef4444' // loss
    return '#949eb7' // neutral
  })

  // 数值颜色
  const valueClass = computed(() => {
    if (trend.value === 'up') return 'bg-profit/10 text-profit'
    if (trend.value === 'down') return 'bg-loss/10 text-loss'
    return 'bg-g-200 text-g-600'
  })

  // 线条宽度
  const strokeWidth = computed(() => {
    return 1.5
  })

  // 端点半径
  const dotRadius = computed(() => {
    return 2
  })

  // 计算路径
  const chartPoints = computed(() => {
    const { data } = props
    if (!data || data.length < 2) return []

    const h = typeof props.height === 'number' ? props.height : parseFloat(props.height)
    const w = typeof props.width === 'number' ? props.width : parseFloat(props.width)

    const minVal = Math.min(...data)
    const maxVal = Math.max(...data)
    const range = maxVal - minVal || 1

    const padding = 2
    const effectiveHeight = h - padding * 2
    const effectiveWidth = w - padding * 2

    return data.map((val, i) => ({
      x: padding + (i / (data.length - 1)) * effectiveWidth,
      y: padding + (1 - (val - minVal) / range) * effectiveHeight,
      value: val
    }))
  })

  // 线条路径
  const linePath = computed(() => {
    const points = chartPoints.value
    if (points.length < 2) return ''

    return points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ')
  })

  // 面积路径
  const areaPath = computed(() => {
    const points = chartPoints.value
    if (points.length < 2) return ''

    const h = typeof props.height === 'number' ? props.height : parseFloat(props.height)
    const w = typeof props.width === 'number' ? props.width : parseFloat(props.width)

    const first = points[0]
    const last = points[points.length - 1]

    return `${linePath.value} L ${last.x} ${h} L ${first.x} ${h} Z`
  })

  // 最后一点
  const lastPoint = computed(() => {
    const points = chartPoints.value
    return points[points.length - 1]
  })

  // 最后值
  const lastValue = computed(() => {
    const points = chartPoints.value
    if (points.length === 0) return undefined
    return points[points.length - 1].value
  })

  // 格式化值
  const formattedValue = computed(() => {
    if (lastValue.value === undefined) return ''
    if (Math.abs(lastValue.value) >= 10000) {
      return (lastValue.value / 10000).toFixed(1) + '万'
    }
    return lastValue.value.toFixed(2)
  })

  // 最高点
  const highPoint = computed(() => {
    const points = chartPoints.value
    if (points.length === 0) return null
    return points.reduce((max, p) => (p.value > max.value ? p : max), points[0])
  })

  // 最低点
  const lowPoint = computed(() => {
    const points = chartPoints.value
    if (points.length === 0) return null
    return points.reduce((min, p) => (p.value < min.value ? p : min), points[0])
  })

  // 容器样式
  const containerStyle = computed(() => {
    return {
      width: typeof props.width === 'number' ? `${props.width}px` : props.width,
      height: typeof props.height === 'number' ? `${props.height}px` : props.height
    }
  })

  // 容器类
  const containerClass = computed(() => {
    return {
      rounded: props.rounded,
      'rounded-sm': props.rounded
    }
  })

  const svgClass = computed(() => {
    return {
      rounded: props.rounded,
      'rounded-sm': props.rounded
    }
  })

  // 值标签样式
  const valueStyle = computed(() => {
    if (!lastPoint.value) return {}
    return {
      right: '2px',
      top: `${Math.max(lastPoint.value.y - 8, 2)}px`
    }
  })

  // ARIA 标签
  const ariaLabel = computed(() => {
    const trendText = trend.value === 'up' ? '上涨' : trend.value === 'down' ? '下跌' : '持平'
    return `${trendText}趋势图`
  })
</script>

<style lang="scss" scoped>
  .chart-line--animated {
    stroke-dasharray: 200;
    stroke-dashoffset: 200;
    animation: chart-draw 1s ease-out forwards;
  }

  @keyframes chart-draw {
    to {
      stroke-dashoffset: 0;
    }
  }

  .chart-dot {
    filter: drop-shadow(0 0 2px rgba(0, 0, 0, 0.2));
  }
</style>
