<!--
  ArtTrendTag - 涨跌趋势标签组件
  用于展示盈亏、涨跌等带有方向指示的数据

  使用示例:
    <ArtTrendTag :value="5.23" suffix="%" />
    <ArtTrendTag :value="-2.1" show-icon />
    <ArtTrendTag value="+1,234" type="profit" />
-->
<template>
  <span
    class="art-trend-tag inline-flex items-center gap-1"
    :class="tagClass"
    role="img"
    :aria-label="ariaLabel"
    :aria-hidden="ariaHidden"
  >
    <!-- 图标 -->
    <ArtSvgIcon
      v-if="showIcon && trend !== 'neutral'"
      :icon="trendIcon"
      :class="iconClass"
      class="art-trend-icon"
      aria-hidden="true"
    />
    <!-- 内容 -->
    <span class="art-trend-value font-mono" :class="valueClass">
      <slot>
        {{ formattedValue }}
      </slot>
    </span>
    <!-- 后缀 -->
    <span v-if="suffix" class="art-trend-suffix" :class="suffixClass">
      {{ suffix }}
    </span>
  </span>
</template>

<script setup lang="ts">
  import { computed } from 'vue'

  defineOptions({ name: 'ArtTrendTag' })

  interface Props {
    /** 数值，正数表示上涨，负数表示下跌 */
    value?: number | string
    /** 后缀文字，如 "%"、"元" */
    suffix?: string
    /** 是否显示箭头图标 */
    showIcon?: boolean
    /** 强制指定类型（覆盖自动判断） */
    type?: 'profit' | 'loss' | 'neutral'
    /** 是否显示正负号 */
    showSign?: boolean
    /** 小数位数（仅对 number 类型生效） */
    decimals?: number
    /** 标签尺寸 */
    size?: 'sm' | 'md' | 'lg'
    /** 是否加粗 */
    bold?: boolean
  }

  const props = withDefaults(defineProps<Props>(), {
    value: 0,
    suffix: '',
    showIcon: true,
    type: undefined,
    showSign: true,
    decimals: 2,
    size: 'md',
    bold: false
  })

  // 计算趋势类型
  const trend = computed<'profit' | 'loss' | 'neutral'>(() => {
    if (props.type !== undefined) return props.type
    const numValue = typeof props.value === 'number' ? props.value : parseFloat(props.value)
    if (isNaN(numValue)) return 'neutral'
    if (numValue > 0) return 'profit'
    if (numValue < 0) return 'loss'
    return 'neutral'
  })

  // 格式化数值
  const formattedValue = computed(() => {
    if (typeof props.value === 'string') {
      return props.value
    }
    const absValue = Math.abs(props.value)
    const formatted = absValue.toFixed(props.decimals)
    if (props.showSign && props.value !== 0) {
      return props.value > 0 ? `+${formatted}` : `-${formatted}`
    }
    return formatted
  })

  // 图标名称
  const trendIcon = computed(() => {
    if (trend.value === 'profit') return 'ri:arrow-up-s-line'
    if (trend.value === 'loss') return 'ri:arrow-down-s-line'
    return ''
  })

  // 容器类
  const tagClass = computed(() => {
    const classes = [`art-trend-tag--${props.size}`]
    if (trend.value === 'profit') classes.push('art-trend-tag--profit')
    if (trend.value === 'loss') classes.push('art-trend-tag--loss')
    if (trend.value === 'neutral') classes.push('art-trend-tag--neutral')
    return classes
  })

  // 图标类
  const iconClass = computed(() => {
    const sizeMap = { sm: 'text-[10px]', md: 'text-xs', lg: 'text-sm' }
    return sizeMap[props.size]
  })

  // 数值类
  const valueClass = computed(() => {
    const classes = []
    if (props.bold) classes.push('font-semibold')
    return classes
  })

  // 后缀类
  const suffixClass = computed(() => {
    const sizeMap = {
      sm: 'text-[10px]',
      md: 'text-xs',
      lg: 'text-sm'
    }
    return sizeMap[props.size]
  })

  // ARIA 标签 - 为屏幕阅读器提供完整的涨跌信息
  const ariaLabel = computed(() => {
    const trendText = trend.value === 'profit' ? '上涨' : trend.value === 'loss' ? '下跌' : '持平'
    return `${trendText}${formattedValue.value}${props.suffix || ''}`
  })

  // 是否隐藏图标（当有文字描述时，图标可以隐藏）
  const ariaHidden = computed(() => false)
</script>

<style lang="scss" scoped>
  // 基础样式
  .art-trend-tag {
    font-weight: 500;
    white-space: nowrap;
  }

  // 尺寸变体
  .art-trend-tag--sm {
    padding: 2px 6px;
    font-size: 0.75rem;
    border-radius: 4px;
  }

  .art-trend-tag--md {
    padding: 4px 8px;
    font-size: 0.875rem;
    border-radius: 6px;
  }

  .art-trend-tag--lg {
    padding: 6px 12px;
    font-size: 1rem;
    border-radius: 8px;
  }

  // 上涨/盈利 - 红色（A股红涨）
  .art-trend-tag--profit {
    color: var(--art-error);
    background-color: oklch(73% 0.15 25.3deg / 12%);

    .dark & {
      color: oklch(73% 0.15 25.3deg);
      background-color: oklch(73% 0.15 25.3deg / 20%);
    }
  }

  // 下跌/亏损 - 绿色（A股绿跌）
  .art-trend-tag--loss {
    color: var(--art-success);
    background-color: oklch(78% 0.17 166.1deg / 12%);

    .dark & {
      color: oklch(78% 0.17 166.1deg);
      background-color: oklch(78% 0.17 166.1deg / 20%);
    }
  }

  // 中性 - 灰色
  .art-trend-tag--neutral {
    color: var(--art-gray-600, var(--art-gray-600));
    background-color: oklch(60% 0 / 0% / 0.08);

    .dark & {
      color: var(--art-gray-400, var(--art-gray-500));
      background-color: oklch(0% 0 / 0% / 0.2);
    }
  }

  // 图标样式
  .art-trend-icon {
    flex-shrink: 0;
  }

  // 数值样式
  .art-trend-value {
    line-height: 1;
  }

  // 后缀样式
  .art-trend-suffix {
    opacity: 0.8;
  }
</style>
