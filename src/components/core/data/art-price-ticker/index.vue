<!--
  ArtPriceTicker - 实时报价数字滚动组件
  用于展示实时变动的价格，支持数字滚动动画和颜色闪烁提示

  使用示例:
    <ArtPriceTicker :value="123.45" :decimals="2" prefix="¥" />
    <ArtPriceTicker :value="stockPrice" :show-change="true" />
    <ArtPriceTicker :value="price" size="lg" :animated="true" />
-->
<template>
  <span
    class="art-price-ticker inline-flex items-baseline font-mono"
    :class="[sizeClass, { 'cursor-pointer': clickable }]"
    :aria-label="ariaLabel"
    role="img"
  >
    <!-- 前缀符号 -->
    <span v-if="prefix" class="price-prefix" :class="prefixClass">
      {{ prefix }}
    </span>

    <!-- 主价格 -->
    <span ref="valueRef" class="price-value relative" :class="[valueClass, flashClass]">
      <!-- 整数部分 -->
      <span class="price-integer">{{ integerPart }}</span>
      <!-- 小数部分 -->
      <span v-if="decimals > 0" class="price-decimal">
        {{ decimalSeparator }}{{ decimalPart }}
      </span>

      <!-- 闪烁效果覆盖层 -->
      <span
        v-if="showChange && animated && lastDirection !== 'none'"
        class="flash-overlay absolute inset-0"
        :class="flashOverlayClass"
      />
    </span>

    <!-- 变化量 -->
    <span v-if="showChange && change !== undefined" class="price-change ml-1" :class="changeClass">
      <ArtSvgIcon
        v-if="showChangeIcon"
        :icon="changeIcon"
        class="inline-block"
        :class="iconClass"
      />
      <span>{{ changePrefix }}{{ formattedChange }}</span>
    </span>

    <!-- 变化百分比 -->
    <span v-if="showPercent" class="price-percent ml-1" :class="percentClass">
      ({{ changePercentPrefix }}{{ formattedPercent }}%)
    </span>
  </span>
</template>

<script setup lang="ts">
  import { computed, ref, watch, onMounted } from 'vue'

  defineOptions({ name: 'ArtPriceTicker' })

  interface Props {
    /** 当前价格 */
    value: number
    /** 前缀符号，如 ¥、$ */
    prefix?: string
    /** 小数位数 */
    decimals?: number
    /** 是否显示变化量 */
    showChange?: boolean
    /** 变化量（不传则自动计算） */
    change?: number
    /** 变化前价格 */
    previousValue?: number
    /** 是否显示变化百分比 */
    showPercent?: boolean
    /** 是否显示变化图标 */
    showChangeIcon?: boolean
    /** 是否启用动画 */
    animated?: boolean
    /** 尺寸: xs(12px) | sm(14px) | md(16px) | lg(20px) | xl(24px) */
    size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl'
    /** 是否可点击 */
    clickable?: boolean
  }

  const props = withDefaults(defineProps<Props>(), {
    prefix: '',
    decimals: 2,
    showChange: false,
    change: undefined,
    previousValue: undefined,
    showPercent: false,
    showChangeIcon: true,
    animated: true,
    size: 'md',
    clickable: false
  })

  const emit = defineEmits<{
    change: [value: number, direction: 'up' | 'down' | 'none']
  }>()

  // 记录上一次的方向
  const lastDirection = ref<'up' | 'down' | 'none'>('none')

  // 闪烁状态
  const flashClass = ref('')

  // 计算实际变化量
  const actualChange = computed(() => {
    if (props.change !== undefined) return props.change
    if (props.previousValue !== undefined) return props.value - props.previousValue
    return 0
  })

  // 计算变化百分比
  const actualChangePercent = computed(() => {
    const prev = props.previousValue || props.value - actualChange.value
    if (prev === 0) return 0
    return (actualChange.value / Math.abs(prev)) * 100
  })

  // 趋势方向
  const trend = computed(() => {
    if (actualChange.value > 0) return 'profit'
    if (actualChange.value < 0) return 'loss'
    return 'neutral'
  })

  // 格式化数字
  const integerPart = computed(() => {
    const val = Math.abs(props.value)
    return Math.floor(val).toLocaleString()
  })

  const decimalPart = computed(() => {
    const val = Math.abs(props.value)
    const decimal = (val % 1).toFixed(props.decimals!).substring(2)
    return decimal.padEnd(props.decimals!, '0')
  })

  const decimalSeparator = computed(() => '.')

  // 格式化变化量
  const formattedChange = computed(() => {
    return Math.abs(actualChange.value).toFixed(props.decimals || 2)
  })

  // 格式化百分比
  const formattedPercent = computed(() => {
    return Math.abs(actualChangePercent.value).toFixed(2)
  })

  // 符号
  const changePrefix = computed(() => {
    return actualChange.value >= 0 ? '+' : '-'
  })

  const changePercentPrefix = computed(() => {
    return actualChange.value >= 0 ? '+' : '-'
  })

  // 尺寸样式
  const sizeClass = computed(() => {
    const classes = {
      xs: 'text-xs',
      sm: 'text-sm',
      md: 'text-base',
      lg: 'text-xl',
      xl: 'text-2xl'
    }
    return classes[props.size]
  })

  const prefixClass = computed(() => {
    const classes = {
      xs: 'text-[10px]',
      sm: 'text-xs',
      md: 'text-sm',
      lg: 'text-lg',
      xl: 'text-xl'
    }
    return classes[props.size]
  })

  const valueClass = computed(() => {
    const classes = {
      xs: 'text-[12px]',
      sm: 'text-sm',
      md: 'text-base',
      lg: 'text-xl',
      xl: 'text-2xl'
    }
    return classes[props.size]
  })

  const iconClass = computed(() => {
    const classes = {
      xs: 'text-[10px]',
      sm: 'text-xs',
      md: 'text-sm',
      lg: 'text-base',
      xl: 'text-lg'
    }
    return classes[props.size]
  })

  // 变化量颜色
  const changeClass = computed(() => {
    if (trend.value === 'profit') return 'text-profit'
    if (trend.value === 'loss') return 'text-loss'
    return 'text-g-500'
  })

  const percentClass = computed(() => {
    if (trend.value === 'profit') return 'text-profit'
    if (trend.value === 'loss') return 'text-loss'
    return 'text-g-500'
  })

  // 闪烁覆盖层样式
  const flashOverlayClass = computed(() => {
    if (trend.value === 'profit') return 'bg-profit-flash'
    if (trend.value === 'loss') return 'bg-loss-flash'
    return ''
  })

  // ARIA 标签
  const ariaLabel = computed(() => {
    let label = `${props.prefix || ''}${props.value.toFixed(props.decimals)}`
    if (props.showChange && actualChange.value !== 0) {
      const direction = trend.value === 'profit' ? '上涨' : '下跌'
      label += `，${direction}${Math.abs(actualChange.value).toFixed(props.decimals)}`
    }
    return label
  })

  // 变化图标
  const changeIcon = computed(() => {
    if (trend.value === 'profit') return 'ri:arrow-up-s-line'
    if (trend.value === 'loss') return 'ri:arrow-down-s-line'
    return ''
  })

  // 监听值变化，触发闪烁动画
  watch(
    () => props.value,
    (newVal, oldVal) => {
      if (!props.animated || newVal === oldVal) return

      const direction = newVal > oldVal ? 'up' : newVal < oldVal ? 'down' : 'none'
      lastDirection.value = direction

      if (direction !== 'none') {
        flashClass.value = direction === 'up' ? 'text-profit' : 'text-loss'

        setTimeout(() => {
          flashClass.value = ''
        }, 600)

        emit('change', newVal, direction)
      }
    }
  )

  onMounted(() => {
    if (props.value !== 0) {
      lastDirection.value = 'none'
    }
  })
</script>

<style lang="scss" scoped>
  @keyframes flash-profit-bg {
    0%,
    100% {
      background-color: transparent;
    }

    50% {
      background-color: oklch(78% 0.17 166.1deg / 15%);
    }
  }

  @keyframes flash-loss-bg {
    0%,
    100% {
      background-color: transparent;
    }

    50% {
      background-color: oklch(73% 0.15 25.3deg / 15%);
    }
  }

  .flash-overlay {
    border-radius: var(--radius-xs);
  }

  .bg-profit-flash {
    animation: flash-profit-bg 0.6s ease-in-out;
  }

  .bg-loss-flash {
    animation: flash-loss-bg 0.6s ease-in-out;
  }

  .price-prefix {
    color: var(--art-gray-600, var(--art-gray-600));

    .dark & {
      color: var(--art-gray-500, var(--art-gray-500));
    }
  }

  .price-value {
    font-weight: 600;
    color: var(--art-gray-900, #323251);

    .dark & {
      color: var(--art-gray-900, #e3e3e8);
    }
  }

  .text-profit {
    color: oklch(58% 0.15 166.1deg);

    .dark & {
      color: oklch(78% 0.17 166.1deg);
    }
  }

  .text-loss {
    color: oklch(53% 0.15 25.3deg);

    .dark & {
      color: oklch(73% 0.15 25.3deg);
    }
  }
</style>
