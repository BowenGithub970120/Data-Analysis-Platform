<!--
  ArtEmptyState - 空状态展示组件
  用于展示空数据、搜索无结果、网络错误等场景

  使用示例:
    <ArtEmptyState type="no-data" title="暂无数据" />
    <ArtEmptyState type="search-empty" description="未找到相关结果" />
    <ArtEmptyState type="network-error" :actions="actions" />
-->
<template>
  <div
    class="art-empty-state flex flex-col items-center justify-center"
    :class="[paddingClass, { 'min-h-[200px]': centered }]"
  >
    <!-- 图标区域 -->
    <div class="empty-icon mb-4" :class="iconClass">
      <ArtSvgIcon :icon="currentIcon" :class="iconSizeClass" />
    </div>

    <!-- 标题 -->
    <h3 v-if="title" class="empty-title mb-1" :class="titleClass">
      {{ title }}
    </h3>

    <!-- 描述 -->
    <p v-if="description" class="empty-description text-center" :class="descClass">
      {{ description }}
    </p>

    <!-- 自定义内容插槽 -->
    <slot />

    <!-- 操作按钮 -->
    <div v-if="actions && actions.length > 0" class="empty-actions mt-4 flex gap-2">
      <button
        v-for="(action, index) in actions"
        :key="index"
        class="action-btn"
        :class="action.class"
        @click="handleAction(action)"
      >
        <ArtSvgIcon v-if="action.icon" :icon="action.icon" class="mr-1" />
        {{ action.label }}
      </button>
    </div>

    <!-- 自定义底部插槽 -->
    <slot name="footer" />
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'

  defineOptions({ name: 'ArtEmptyState' })

  interface Action {
    label: string
    onClick?: () => void
    to?: string
    icon?: string
    class?: string
    type?: 'primary' | 'default'
  }

  interface Props {
    /** 空状态类型 */
    type?: 'no-data' | 'search-empty' | 'network-error' | 'custom'
    /** 自定义图标 */
    icon?: string
    /** 标题 */
    title?: string
    /** 描述文字 */
    description?: string
    /** 操作按钮配置 */
    actions?: Action[]
    /** 是否居中显示 */
    centered?: boolean
    /** 尺寸: sm | md | lg */
    size?: 'sm' | 'md' | 'lg'
  }

  const props = withDefaults(defineProps<Props>(), {
    type: 'no-data',
    icon: '',
    title: '',
    description: '',
    actions: () => [],
    centered: true,
    size: 'md'
  })

  const emit = defineEmits<{
    action: [action: Action]
  }>()

  // 根据类型获取默认图标
  const currentIcon = computed(() => {
    if (props.icon) return props.icon

    const iconMap: Record<string, string> = {
      'no-data': 'ri:inbox-2-line',
      'search-empty': 'ri:search-line',
      'network-error': 'ri:wifi-off-line',
      custom: 'ri:file-3-line'
    }
    return iconMap[props.type]
  })

  // 根据类型获取默认标题
  const _defaultTitle = computed(() => {
    if (props.title) return props.title

    const titleMap: Record<string, string> = {
      'no-data': '暂无数据',
      'search-empty': '未找到相关结果',
      'network-error': '网络异常',
      custom: ''
    }
    return titleMap[props.type]
  })

  // 根据类型获取默认描述
  const _defaultDescription = computed(() => {
    if (props.description) return props.description

    const descMap: Record<string, string> = {
      'no-data': '当前列表为空，请稍后再试',
      'search-empty': '请尝试更换关键词或筛选条件',
      'network-error': '请检查网络连接后重试',
      custom: ''
    }
    return descMap[props.type]
  })

  // 图标颜色
  const iconClass = computed(() => {
    const classMap: Record<string, string> = {
      'no-data': 'text-g-400',
      'search-empty': 'text-g-400',
      'network-error': 'text-g-400',
      custom: 'text-g-400'
    }
    return classMap[props.type]
  })

  // 尺寸样式
  const iconSizeClass = computed(() => {
    const sizeMap = {
      sm: 'text-3xl',
      md: 'text-5xl',
      lg: 'text-6xl'
    }
    return sizeMap[props.size]
  })

  const paddingClass = computed(() => {
    const sizeMap = {
      sm: 'py-4 px-4',
      md: 'py-8 px-6',
      lg: 'py-12 px-8'
    }
    return sizeMap[props.size]
  })

  const titleClass = computed(() => {
    const sizeMap = {
      sm: 'text-sm',
      md: 'text-base',
      lg: 'text-lg'
    }
    return sizeMap[props.size]
  })

  const descClass = computed(() => {
    const sizeMap = {
      sm: 'text-xs',
      md: 'text-sm',
      lg: 'text-base'
    }
    return sizeMap[props.size]
  })

  const handleAction = (action: Action) => {
    if (action.onClick) {
      action.onClick()
    }
    emit('action', action)
  }
</script>

<style lang="scss" scoped>
  .empty-title {
    font-weight: 500;
    color: var(--art-gray-700, var(--art-gray-700));

    .dark & {
      color: var(--art-gray-300, #393946);
    }
  }

  .empty-description {
    max-width: 280px;
    color: var(--art-gray-500, var(--art-gray-500));

    .dark & {
      color: var(--art-gray-500, var(--art-gray-500));
    }
  }

  .action-btn {
    display: inline-flex;
    align-items: center;
    padding: var(--space-2) var(--space-4);
    font-size: 0.875rem;
    font-weight: 500;
    border-radius: var(--radius-sm);
    transition: all 150ms ease;

    &.primary,
    &[class*='primary'] {
      color: white;
      background-color: oklch(70% 0.23 260deg);

      &:hover {
        background-color: oklch(65% 0.2 260deg);
      }
    }

    &:not([class*='primary']) {
      color: var(--art-gray-700, var(--art-gray-700));
      background-color: transparent;
      border: 1px solid var(--default-border, var(--default-border));

      .dark & {
        color: var(--art-gray-300, #393946);
        border-color: rgb(255 255 255 / 10%);
      }

      &:hover {
        background-color: var(--art-hover-color, var(--art-gray-200));
      }
    }
  }
</style>
