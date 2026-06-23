<!--
  ArtFundFlow - 资金流向指示组件
  用于展示资金流入/流出情况

  使用示例:
    <ArtFundFlow :value="1000000" />
    <ArtFundFlow :value="-500000" label="主力净流入" show-bar />
    <ArtFundFlow :value="1500000" :compare-value="1000000" show-compare />
-->
<template>
  <div
    class="art-fund-flow inline-flex items-center gap-2"
    :class="[sizeClass, { 'flex-col': vertical }]"
    role="img"
    :aria-label="ariaLabel"
  >
    <!-- 方向指示器 -->
    <div
      class="flow-indicator flex items-center gap-1"
      :class="[indicatorClass, { 'flex-col': vertical }]"
    >
      <ArtSvgIcon :icon="flowIcon" :class="iconClass" />
      <span class="flow-label text-xs font-medium">{{ flowLabel }}</span>
    </div>

    <!-- 数值 -->
    <div class="flow-value font-mono font-semibold" :class="valueClass">
      {{ formattedValue }}
    </div>

    <!-- 流向条 -->
    <div v-if="showBar" class="flow-bar flex items-center" :class="{ 'flex-col': vertical }">
      <div class="bar-track h-1.5 rounded-full overflow-hidden" :class="barTrackClass">
        <div
          class="bar-fill transition-all duration-500 ease-out"
          :class="barFillClass"
          :style="{ width: barWidth }"
        />
      </div>
    </div>

    <!-- 对比箭头 -->
    <div
      v-if="showCompare && compareValue !== undefined"
      class="compare-indicator flex items-center gap-0.5"
      :class="compareClass"
    >
      <ArtSvgIcon :icon="compareIcon" class="text-xs" />
      <span class="text-xs">{{ formattedCompare }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'

  defineOptions({ name: 'ArtFundFlow' })

  interface Props {
    /** 资金数值，正数表示流入，负数表示流出 */
    value: number
    /** 标签文字 */
    label?: string
    /** 单位 */
    unit?: '元' | '万' | '亿'
    /** 是否显示流向条 */
    showBar?: boolean
    /** 最大值（用于计算条形图宽度） */
    maxValue?: number
    /** 对比值 */
    compareValue?: number
    /** 是否显示对比 */
    showCompare?: boolean
    /** 尺寸 */
    size?: 'sm' | 'md' | 'lg'
    /** 是否垂直排列 */
    vertical?: boolean
  }

  const props = withDefaults(defineProps<Props>(), {
    label: '',
    unit: '万',
    showBar: true,
    maxValue: undefined,
    compareValue: undefined,
    showCompare: false,
    size: 'md',
    vertical: false
  })

  // 流向类型
  const flowType = computed(() => {
    if (props.value > 0) return 'inflow'
    if (props.value < 0) return 'outflow'
    return 'neutral'
  })

  // 流向标签
  const flowLabel = computed(() => {
    if (props.label) return props.label
    if (flowType.value === 'inflow') return '流入'
    if (flowType.value === 'outflow') return '流出'
    return '持平'
  })

  // 流向图标
  const flowIcon = computed(() => {
    if (flowType.value === 'inflow') return 'ri:arrow-up-line'
    if (flowType.value === 'outflow') return 'ri:arrow-down-line'
    return 'ri:minus-line'
  })

  // 指示器颜色类
  const indicatorClass = computed(() => {
    if (flowType.value === 'inflow') return 'text-profit'
    if (flowType.value === 'outflow') return 'text-loss'
    return 'text-g-500'
  })

  // 数值颜色类
  const valueClass = computed(() => {
    if (flowType.value === 'inflow') return 'text-profit'
    if (flowType.value === 'outflow') return 'text-loss'
    return 'text-g-500'
  })

  // 格式化数值
  const formattedValue = computed(() => {
    const absValue = Math.abs(props.value)
    let formatted: string
    let displayUnit = props.unit

    switch (props.unit) {
      case '亿':
        formatted = (absValue / 100000000).toFixed(2)
        break
      case '万':
        formatted = (absValue / 10000).toFixed(2)
        break
      default:
        formatted = absValue.toFixed(2)
        displayUnit = '元'
    }

    const prefix = props.value >= 0 ? '+' : '-'
    return `${prefix}${formatted}${displayUnit}`
  })

  // 条形图轨道类
  const barTrackClass = computed(() => {
    return 'w-16 bg-g-200 dark:bg-g-700'
  })

  // 条形图填充类
  const barFillClass = computed(() => {
    if (flowType.value === 'inflow') return 'bg-profit h-full rounded-full'
    if (flowType.value === 'outflow') return 'bg-loss h-full rounded-full'
    return 'bg-g-400 h-full rounded-full'
  })

  // 条形图宽度
  const barWidth = computed(() => {
    const max = props.maxValue || Math.max(Math.abs(props.value), Math.abs(props.compareValue || 0))
    if (max === 0) return '50%'
    const percent = (Math.abs(props.value) / max) * 100
    return `${Math.min(Math.max(percent, 5), 100)}%`
  })

  // 对比箭头
  const compareIcon = computed(() => {
    if (props.compareValue === undefined) return ''
    if (props.value > props.compareValue) return 'ri:arrow-up-s-line'
    if (props.value < props.compareValue) return 'ri:arrow-down-s-line'
    return 'ri:minus-line'
  })

  // 对比颜色
  const compareClass = computed(() => {
    if (props.compareValue === undefined) return ''
    if (props.value > props.compareValue) return 'text-profit'
    if (props.value < props.compareValue) return 'text-loss'
    return 'text-g-500'
  })

  // 格式化对比值
  const formattedCompare = computed(() => {
    if (props.compareValue === undefined) return ''
    const diff = props.value - props.compareValue
    const absValue = Math.abs(diff)
    let formatted: string

    if (absValue >= 100000000) {
      formatted = `${(absValue / 100000000).toFixed(2)}亿`
    } else if (absValue >= 10000) {
      formatted = `${(absValue / 10000).toFixed(2)}万`
    } else {
      formatted = absValue.toFixed(0)
    }

    return diff >= 0 ? `+${formatted}` : `-${formatted}`
  })

  // 尺寸样式
  const sizeClass = computed(() => {
    const classes = {
      sm: 'gap-1 text-xs',
      md: 'gap-2 text-sm',
      lg: 'gap-3 text-base'
    }
    return classes[props.size]
  })

  const iconClass = computed(() => {
    const classes = {
      sm: 'text-xs',
      md: 'text-sm',
      lg: 'text-base'
    }
    return classes[props.size]
  })

  // ARIA 标签
  const ariaLabel = computed(() => {
    const direction = flowType.value === 'inflow' ? '流入' : '流出'
    return `${direction} ${formattedValue.value}`
  })
</script>
