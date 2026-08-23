<template>
  <svg
    :width="width"
    :height="height"
    :viewBox="`0 0 ${width} ${height}`"
    class="sparkline-bar"
    @click="$emit('click')"
  >
    <defs>
      <linearGradient :id="gradientId" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" :stop-color="lineColor" stop-opacity="0.25" />
        <stop offset="100%" :stop-color="lineColor" stop-opacity="0" />
      </linearGradient>
    </defs>
    <!-- 填充区域 -->
    <polygon :points="areaPoints" :fill="`url(#${gradientId})`" />
    <!-- 折线 -->
    <polyline
      :points="linePoints"
      fill="none"
      :stroke="lineColor"
      stroke-width="1.5"
      stroke-linejoin="round"
      stroke-linecap="round"
    />
  </svg>
</template>

<script setup lang="ts">
  /**
   * SparklineBar
   * ============
   * SVG 迷你折线图组件，用于在 BalanceSheetSection 大表的每行指标末尾
   * 展示全部年份的趋势。点击 emit click 事件，父组件打开 Modal 显示完整 ECharts 折线图。
   *
   * 设计要点：
   *   - 纯 SVG 实现（无 ECharts 依赖），保证 100+ 实例无性能压力
   *   - 颜色自动判断：末值 vs 首值
   *   - hover 时 cursor: pointer + 轻微放大/阴影效果
   */
  import { computed } from 'vue'

  // ━━━ Props ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  interface Props {
    /** 数值数组（全部年份，升序） */
    data: number[]
    /** 宽度 px，默认 80 */
    width?: number
    /** 高度 px，默认 24 */
    height?: number
    /** 线条颜色，默认自动计算（末值>首值→绿，末值<首值→红，差值<1%→灰） */
    color?: string
  }

  const props = withDefaults(defineProps<Props>(), {
    width: 80,
    height: 24,
    color: ''
  })

  // ━━━ Emits ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const _emit = defineEmits<{
    click: []
  }>()

  // ━━━ 唯一渐变 ID ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  let _uid = 0
  const gradientId = `sparkline-grad-${++_uid}`

  // ━━━ 颜色计算 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  const lineColor = computed(() => {
    if (props.color) return props.color
    if (props.data.length < 2) return '#64748b'

    const first = props.data[0]
    const last = props.data[props.data.length - 1]

    if (first === 0) return '#64748b'

    const pct = (last - first) / Math.abs(first)
    if (Math.abs(pct) < 0.01) return '#64748b'

    return pct > 0 ? '#16a34a' : '#dc2626'
  })

  // ━━━ SVG 坐标计算 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  /** 将 data 数组映射到 SVG 坐标空间 */
  const linePoints = computed(() => {
    if (props.data.length === 0) return ''

    const w = props.width
    const h = props.height
    const padding = 2
    const usableW = w - padding * 2
    const usableH = h - padding * 2

    const min = Math.min(...props.data)
    const max = Math.max(...props.data)
    const range = max - min || 1 // 避免除零

    return props.data
      .map((v, i) => {
        const x = padding + (i / Math.max(props.data.length - 1, 1)) * usableW
        const y = padding + usableH - ((v - min) / range) * usableH
        return `${x.toFixed(1)},${y.toFixed(1)}`
      })
      .join(' ')
  })

  /** 面积填充多边形（折线 + 底部两个角） */
  const areaPoints = computed(() => {
    if (props.data.length === 0) return ''

    const w = props.width
    const h = props.height
    const padding = 2
    const usableW = w - padding * 2
    const usableH = h - padding * 2

    const min = Math.min(...props.data)
    const max = Math.max(...props.data)
    const range = max - min || 1

    const topPoints = props.data.map((v, i) => {
      const x = padding + (i / Math.max(props.data.length - 1, 1)) * usableW
      const y = padding + usableH - ((v - min) / range) * usableH
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })

    // 底部右下角和左下角
    const bottomRight = `${(padding + usableW).toFixed(1)},${(padding + usableH).toFixed(1)}`
    const bottomLeft = `${padding.toFixed(1)},${(padding + usableH).toFixed(1)}`

    return `${topPoints.join(' ')} ${bottomRight} ${bottomLeft}`
  })
</script>

<style scoped lang="scss">
  .sparkline-bar {
    padding: 2px;
    vertical-align: middle;
    cursor: pointer;
    border-radius: 4px;
    transition:
      transform 0.15s ease,
      filter 0.15s ease;

    &:hover {
      filter: brightness(1.1);
      transform: scale(1.15);
    }
  }

  // ━━━ 暗色模式适配 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  .dark .sparkline-bar {
    &:hover {
      filter: brightness(1.25);
    }
  }
</style>
