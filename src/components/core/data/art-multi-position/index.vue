<!--
  ArtMultiPosition - 多空仓位对比组件
  用于展示多空双方仓位对比情况

  使用示例:
    <ArtMultiPosition :long="65" :short="35" />
    <ArtMultiPosition :long="520000" :short="380000" unit="元" show-value />
    <ArtMultiPosition :long="0.6" :short="0.4" type="percent" />
-->
<template>
  <div class="art-multi-position" :class="sizeClass" role="img" :aria-label="ariaLabel">
    <!-- 多头标签 -->
    <div class="position-label position-long flex items-center gap-1">
      <ArtSvgIcon icon="ri:arrow-up-circle-fill" :class="iconClass" class="text-profit" />
      <span class="label-text">{{ longLabel }}</span>
      <span class="label-value text-profit">{{ longPercent }}%</span>
    </div>

    <!-- 对比条 -->
    <div class="position-bar flex h-2 rounded-full overflow-hidden bg-g-200 dark:bg-g-700">
      <!-- 多头部分 -->
      <div
        class="bar-long transition-all duration-500 ease-out rounded-l-full"
        :class="barClass"
        :style="{ width: `${longPercent}%` }"
      />
      <!-- 空头部分 -->
      <div
        class="bar-short transition-all duration-500 ease-out rounded-r-full"
        :style="{ width: `${shortPercent}%` }"
      />
    </div>

    <!-- 数值显示 -->
    <div v-if="showValue" class="position-values flex justify-between text-xs">
      <span class="value-long text-profit">
        {{ formattedLong }}
      </span>
      <span class="value-short text-loss">
        {{ formattedShort }}
      </span>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'

  defineOptions({ name: 'ArtMultiPosition' })

  interface Props {
    /** 多头数值 */
    long: number
    /** 空头数值 */
    short: number
    /** 数值类型: number(数量) | percent(百分比 0-1) */
    type?: 'number' | 'percent'
    /** 单位 */
    unit?: string
    /** 是否显示具体数值 */
    showValue?: boolean
    /** 多头标签 */
    longLabel?: string
    /** 空头标签 */
    shortLabel?: string
    /** 尺寸 */
    size?: 'sm' | 'md' | 'lg'
  }

  const props = withDefaults(defineProps<Props>(), {
    type: 'number',
    unit: '',
    showValue: false,
    longLabel: '多头',
    shortLabel: '空头',
    size: 'md'
  })

  // 计算百分比
  const total = computed(() => props.long + props.short)

  const longPercent = computed(() => {
    if (total.value === 0) return 50
    if (props.type === 'percent') {
      return Math.round(props.long * 100)
    }
    return Math.round((props.long / total.value) * 100)
  })

  const shortPercent = computed(() => {
    return 100 - longPercent.value
  })

  // 格式化数值
  const formattedLong = computed(() => {
    return formatValue(props.long)
  })

  const formattedShort = computed(() => {
    return formatValue(props.short)
  })

  const formatValue = (val: number): string => {
    if (val >= 100000000) {
      return `${(val / 100000000).toFixed(2)}亿${props.unit}`
    } else if (val >= 10000) {
      return `${(val / 10000).toFixed(2)}万${props.unit}`
    }
    return `${val.toFixed(2)}${props.unit}`
  }

  // 尺寸样式
  const sizeClass = computed(() => {
    const classes = {
      sm: 'gap-1.5',
      md: 'gap-2',
      lg: 'gap-3'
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

  const barClass = computed(() => {
    return 'bg-gradient-to-r from-emerald-500 to-emerald-400'
  })

  // ARIA 标签
  const ariaLabel = computed(() => {
    return `${props.longLabel}占${longPercent.value}%，${props.shortLabel}占${shortPercent.value}%`
  })
</script>

<style lang="scss" scoped>
  .bar-short {
    background: linear-gradient(to right, var(--art-error), #f87171);
  }

  .value-long,
  .value-short {
    font-family: 'JetBrains Mono', monospace;
  }
</style>
