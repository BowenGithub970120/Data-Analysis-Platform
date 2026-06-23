<!--
  ArtStockCode - 股票/基金代码展示组件
  用于展示股票、基金等金融产品的代码和名称

  使用示例:
    <ArtStockCode code="000001" name="平安银行" />
    <ArtStockCode code="510300" name="沪深300ETF" type="fund" />
    <ArtStockCode code="AAPL" market="US" />
-->
<template>
  <component
    :is="clickable ? 'button' : 'span'"
    class="art-stock-code inline-flex items-center gap-2 group"
    :class="[sizeClass, { 'cursor-pointer hover:opacity-80': clickable }]"
    :disabled="disabled"
    @click="handleClick"
  >
    <!-- 市场标识 -->
    <span
      v-if="showMarket && market"
      class="market-tag rounded px-1 text-[10px] font-medium"
      :class="marketClass"
    >
      {{ marketLabel }}
    </span>

    <!-- 代码 -->
    <span class="stock-code font-mono font-medium" :class="codeClass">
      {{ displayCode }}
    </span>

    <!-- 名称 -->
    <span v-if="name" class="stock-name" :class="nameClass">
      {{ name }}
    </span>

    <!-- 可点击指示 -->
    <ArtSvgIcon
      v-if="clickable"
      icon="ri:arrow-right-s-line"
      class="text-g-400 opacity-0 group-hover:opacity-100 transition-opacity tad-200"
      :class="iconSizeClass"
    />
  </component>
</template>

<script setup lang="ts">
  import { computed } from 'vue'

  defineOptions({ name: 'ArtStockCode' })

  interface Props {
    /** 股票/基金代码 */
    code: string
    /** 证券名称 */
    name?: string
    /** 市场类型: CN(沪深) | HK(港股) | US(美股) | SH(上海) | SZ(深圳) */
    market?: 'CN' | 'HK' | 'US' | 'SH' | 'SZ' | string
    /** 证券类型: stock(股票) | fund(基金) | bond(债券) | index(指数) */
    type?: 'stock' | 'fund' | 'bond' | 'index'
    /** 是否可点击 */
    clickable?: boolean
    /** 是否禁用 */
    disabled?: boolean
    /** 是否显示市场标识 */
    showMarket?: boolean
    /** 尺寸 */
    size?: 'xs' | 'sm' | 'md' | 'lg'
  }

  const props = withDefaults(defineProps<Props>(), {
    name: '',
    market: 'CN',
    type: 'stock',
    clickable: true,
    disabled: false,
    showMarket: true,
    size: 'md'
  })

  const emit = defineEmits<{
    click: [code: string]
  }>()

  // 显示代码（根据市场类型添加前缀）
  const displayCode = computed(() => {
    const codeMap: Record<string, string> = {
      SH: 'SH.',
      SZ: 'SZ.',
      HK: 'HK.',
      US: '$'
    }
    const prefix = codeMap[props.market] || ''
    return `${prefix}${props.code}`
  })

  // 市场标签
  const marketLabel = computed(() => {
    const labels: Record<string, string> = {
      CN: '沪深',
      SH: '沪',
      SZ: '深',
      HK: '港',
      US: '美'
    }
    return labels[props.market] || props.market
  })

  // 市场标签颜色
  const marketClass = computed(() => {
    const classes: Record<string, string> = {
      CN: 'bg-g-200 text-g-700',
      SH: 'bg-red-100 text-red-600',
      SZ: 'bg-blue-100 text-blue-600',
      HK: 'bg-yellow-100 text-yellow-600',
      US: 'bg-purple-100 text-purple-600'
    }
    return classes[props.market] || 'bg-g-200 text-g-600'
  })

  // 尺寸样式
  const sizeClass = computed(() => {
    const classes = {
      xs: 'text-xs gap-1',
      sm: 'text-sm gap-1.5',
      md: 'text-base gap-2',
      lg: 'text-lg gap-2'
    }
    return classes[props.size]
  })

  const iconSizeClass = computed(() => {
    const classes = {
      xs: 'text-xs',
      sm: 'text-sm',
      md: 'text-base',
      lg: 'text-lg'
    }
    return classes[props.size]
  })

  const codeClass = computed(() => {
    const classes = {
      xs: 'text-[10px]',
      sm: 'text-xs',
      md: 'text-sm',
      lg: 'text-base'
    }
    return classes[props.size]
  })

  const nameClass = computed(() => {
    const classes = {
      xs: 'text-[10px]',
      sm: 'text-xs',
      md: 'text-sm',
      lg: 'text-base'
    }
    return classes[props.size]
  })

  const handleClick = () => {
    if (!props.disabled && props.clickable) {
      emit('click', props.code)
    }
  }
</script>

<style lang="scss" scoped>
  .art-stock-code {
    user-select: none;

    &:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
  }

  .stock-code {
    color: var(--art-gray-900, #323251);

    .dark & {
      color: var(--art-gray-900, #e3e3e8);
    }
  }

  .stock-name {
    color: var(--art-gray-600, var(--art-gray-600));

    .dark & {
      color: var(--art-gray-500, var(--art-gray-500));
    }
  }
</style>
