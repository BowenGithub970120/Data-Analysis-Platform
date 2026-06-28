<!--
  ArtProfitLoss - 盈亏数值展示组件
  用于展示股票收益、账户盈亏等大字号数据

  使用示例:
    <ArtProfitLoss :value="1234.56" currency="CNY" />
    <ArtProfitLoss :value="-500" show-change />
    <ArtProfitLoss :value="5.23" type="percent" />
-->
<template>
  <div class="art-profit-loss inline-flex items-baseline gap-1" :class="containerClass">
    <!-- 符号 -->
    <span
      v-if="showSign && trend !== 'neutral'"
      class="art-profit-loss__sign font-mono"
      :class="signClass"
    >
      {{ trend === 'profit' ? '+' : '-' }}
    </span>
    <!-- 数值 -->
    <span class="art-profit-loss__value font-mono" :class="valueClass">
      <slot>{{ formattedValue }}</slot>
    </span>
    <!-- 单位/后缀 -->
    <span v-if="unit" class="art-profit-loss__unit" :class="unitClass">
      {{ unit }}
    </span>
    <!-- 变化量（可选） -->
    <span v-if="change !== undefined" class="art-profit-loss__change" :class="changeClass">
      (<ArtTrendTag :value="change" :decimals="changeDecimals" :show-icon="false" />)
    </span>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ArtTrendTag from '../art-trend-tag/index.vue'

  defineOptions({ name: 'ArtProfitLoss' })

  interface Props {
    /** 数值，正数表示盈利，负数表示亏损 */
    value: number
    /** 显示单位，如 "元"、"%"、"USD" */
    unit?: string
    /** 是否显示正负符号 */
    showSign?: boolean
    /** 强制指定类型 */
    type?: 'profit' | 'loss' | 'neutral'
    /** 数值类型：currency-货币, percent-百分比, number-数字 */
    valueType?: 'currency' | 'percent' | 'number'
    /** 小数位数 */
    decimals?: number
    /** 是否使用千分位分隔符 */
    separator?: boolean
    /** 字体大小 */
    size?: 'sm' | 'md' | 'lg' | 'xl'
    /** 是否加粗 */
    bold?: boolean
    /** 变化量（用于显示括号内的涨跌） */
    change?: number
    /** 变化量小数位数 */
    changeDecimals?: number
  }

  const props = withDefaults(defineProps<Props>(), {
    unit: '',
    showSign: true,
    type: undefined,
    valueType: 'number',
    decimals: 2,
    separator: true,
    size: 'md',
    bold: true,
    change: undefined,
    changeDecimals: 2
  })

  // 计算趋势类型
  const trend = computed<'profit' | 'loss' | 'neutral'>(() => {
    if (props.type !== undefined) return props.type
    if (props.value > 0) return 'profit'
    if (props.value < 0) return 'loss'
    return 'neutral'
  })

  // 格式化数值
  const formattedValue = computed(() => {
    const absValue = Math.abs(props.value)

    // 根据类型格式化
    let formatted: string
    switch (props.valueType) {
      case 'currency':
        formatted = absValue.toLocaleString('zh-CN', {
          minimumFractionDigits: props.decimals,
          maximumFractionDigits: props.decimals
        })
        break
      case 'percent':
        formatted = absValue.toFixed(props.decimals)
        break
      default:
        formatted = props.separator
          ? absValue.toLocaleString('zh-CN', {
              minimumFractionDigits: props.decimals,
              maximumFractionDigits: props.decimals
            })
          : absValue.toFixed(props.decimals)
    }

    return formatted
  })

  // 容器类
  const containerClass = computed(() => [`art-profit-loss--${props.size}`])

  // 符号类
  const signClass = computed(() => {
    const classes = []
    if (props.bold) classes.push('font-semibold')
    return classes
  })

  // 数值类
  const valueClass = computed(() => {
    const classes = []
    if (props.bold) classes.push('font-bold')
    classes.push(`text-${trend.value}`)
    return classes
  })

  // 单位类
  const unitClass = computed(() => {
    const sizeMap = {
      sm: 'text-xs',
      md: 'text-sm',
      lg: 'text-base',
      xl: 'text-lg'
    }
    return sizeMap[props.size]
  })

  // 变化量类
  const changeClass = computed(() => {
    const sizeMap = {
      sm: 'text-xs',
      md: 'text-xs',
      lg: 'text-sm',
      xl: 'text-base'
    }
    return [sizeMap[props.size], 'opacity-80']
  })
</script>

<style lang="scss" scoped>
  .art-profit-loss {
    line-height: 1.2;
  }

  // 尺寸变体
  .art-profit-loss--sm {
    font-size: 0.875rem;
  }

  .art-profit-loss--md {
    font-size: 1.125rem;
  }

  .art-profit-loss--lg {
    font-size: 1.5rem;
  }

  .art-profit-loss--xl {
    font-size: 2rem;
  }

  // 涨跌颜色（A股红涨绿跌）
  .text-profit {
    color: var(--art-error);

    .dark & {
      color: oklch(73% 0.15 25.3deg);
    }
  }

  .text-loss {
    color: var(--art-success);

    .dark & {
      color: oklch(78% 0.17 166.1deg);
    }
  }

  .text-neutral {
    color: var(--art-gray-600, var(--art-gray-600));

    .dark & {
      color: var(--art-gray-400, var(--art-gray-500));
    }
  }

  // 符号样式
  .art-profit-loss__sign {
    font-weight: inherit;
  }

  // 单位样式
  .art-profit-loss__unit {
    font-weight: normal;
    opacity: 0.7;
  }

  // 变化量样式
  .art-profit-loss__change {
    font-weight: normal;
  }
</style>
