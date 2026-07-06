<!--
  ArtErrorPage - 错误页面组件
  用于展示 404、403、500 等错误页面

  使用示例:
    <ArtErrorPage status="404" />
    <ArtErrorPage status="403" title="权限不足" description="请联系管理员" />
    <ArtErrorPage status="500" :actions="actions" />
-->
<template>
  <div class="art-error-page flex flex-col items-center justify-center min-h-[60vh] px-4">
    <!-- 错误状态码 -->
    <div class="error-status mb-6" :class="statusClass">
      <span class="status-number font-bold">{{ status }}</span>
      <span v-if="subStatus" class="status-sub font-bold">{{ subStatus }}</span>
    </div>

    <!-- 错误图标 -->
    <div class="error-icon mb-6">
      <ArtSvgIcon :icon="errorIcon" class="text-g-300" :class="iconSizeClass" />
    </div>

    <!-- 标题 -->
    <h1 class="error-title mb-2 text-center" :class="titleClass">
      {{ title }}
    </h1>

    <!-- 描述 -->
    <p v-if="description" class="error-description text-center mb-6" :class="descClass">
      {{ description }}
    </p>

    <!-- 额外信息插槽 -->
    <slot />

    <!-- 操作按钮 -->
    <div class="error-actions flex gap-3 flex-wrap justify-center">
      <button v-if="showBack" class="action-btn action-btn--primary" @click="handleBack">
        <ArtSvgIcon icon="ri:arrow-left-line" class="mr-1" />
        返回上一页
      </button>

      <button v-if="showHome" class="action-btn action-btn--default" @click="handleHome">
        <ArtSvgIcon icon="ri:home-4-line" class="mr-1" />
        返回首页
      </button>

      <button
        v-for="(action, index) in customActions"
        :key="index"
        class="action-btn"
        :class="action.class || 'action-btn--default'"
        @click="handleAction(action)"
      >
        <ArtSvgIcon v-if="action.icon" :icon="action.icon" class="mr-1" />
        {{ action.label }}
      </button>

      <!-- 刷新按钮 -->
      <button v-if="showRefresh" class="action-btn action-btn--default" @click="handleRefresh">
        <ArtSvgIcon icon="ri:refresh-line" class="mr-1" />
        刷新重试
      </button>
    </div>

    <!-- 底部信息 -->
    <div v-if="showFooter" class="error-footer mt-8 text-center">
      <p class="text-xs text-g-400"> 如果问题持续存在，请联系管理员或技术支持 </p>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useRouter } from 'vue-router'

  defineOptions({ name: 'ArtErrorPage' })

  interface Action {
    label: string
    onClick?: () => void
    icon?: string
    class?: string
  }

  interface Props {
    /** HTTP 状态码或错误码 */
    status?: string | number
    /** 次要状态码 */
    subStatus?: string
    /** 自定义图标 */
    icon?: string
    /** 标题 */
    title?: string
    /** 描述 */
    description?: string
    /** 自定义操作 */
    customActions?: Action[]
    /** 是否显示返回按钮 */
    showBack?: boolean
    /** 是否显示首页按钮 */
    showHome?: boolean
    /** 是否显示刷新按钮 */
    showRefresh?: boolean
    /** 是否显示底部提示 */
    showFooter?: boolean
    /** 尺寸: sm | md | lg */
    size?: 'sm' | 'md' | 'lg'
  }

  const props = withDefaults(defineProps<Props>(), {
    status: '404',
    subStatus: '',
    icon: '',
    title: '',
    description: '',
    customActions: () => [],
    showBack: true,
    showHome: true,
    showRefresh: false,
    showFooter: true,
    size: 'md'
  })

  const emit = defineEmits<{
    back: []
    home: []
    refresh: []
    action: [action: Action]
  }>()

  const router = useRouter()

  // 错误类型
  const errorType = computed(() => {
    const statusStr = String(props.status)
    if (statusStr.startsWith('4')) return 'client-error'
    if (statusStr.startsWith('5')) return 'server-error'
    if (statusStr === '403' || statusStr === 'permission') return 'forbidden'
    if (statusStr === 'network') return 'network'
    return 'unknown'
  })

  // 默认错误图标
  const errorIcon = computed(() => {
    if (props.icon) return props.icon

    const iconMap: Record<string, string> = {
      'client-error': 'ri:file-warning-line',
      'server-error': 'ri:server-line',
      forbidden: 'ri:shield-close-line',
      network: 'ri:wifi-off-line',
      unknown: 'ri:error-warning-line'
    }
    return iconMap[errorType.value]
  })

  // 默认标题
  const defaultTitle = computed(() => {
    if (props.title) return props.title

    const titleMap: Record<string, string> = {
      'client-error': '页面未找到',
      'server-error': '服务器错误',
      forbidden: '权限不足',
      network: '网络连接失败',
      unknown: '出错了'
    }
    return titleMap[errorType.value]
  })

  // 默认描述
  const defaultDescription = computed(() => {
    if (props.description) return props.description

    const descMap: Record<string, string> = {
      'client-error': '抱歉，您访问的页面不存在或已被移除',
      'server-error': '抱歉，服务器正在开小差，请稍后再试',
      forbidden: '抱歉，您没有权限访问此页面',
      network: '请检查您的网络连接后重试',
      unknown: '发生了未知错误，请稍后再试'
    }
    return descMap[errorType.value]
  })

  // 状态码样式
  const statusClass = computed(() => {
    const classMap: Record<string, string> = {
      'client-error': 'text-g-200 dark:text-g-700',
      'server-error': 'text-loss/20',
      forbidden: 'text-warning/20',
      network: 'text-g-200 dark:text-g-700',
      unknown: 'text-g-200 dark:text-g-700'
    }
    return classMap[errorType.value]
  })

  // 尺寸样式
  const iconSizeClass = computed(() => {
    const sizeMap = {
      sm: 'text-4xl',
      md: 'text-6xl',
      lg: 'text-8xl'
    }
    return sizeMap[props.size]
  })

  const titleClass = computed(() => {
    const sizeMap = {
      sm: 'text-lg',
      md: 'text-xl',
      lg: 'text-2xl'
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

  // 操作处理
  const handleBack = () => {
    router.back()
    emit('back')
  }

  const handleHome = () => {
    router.push('/')
    emit('home')
  }

  const handleRefresh = () => {
    window.location.reload()
    emit('refresh')
  }

  const handleAction = (action: Action) => {
    if (action.onClick) {
      action.onClick()
    }
    emit('action', action)
  }
</script>

<style lang="scss" scoped>
  .error-status {
    position: relative;
    line-height: 1;
  }

  .status-number {
    font-family: 'JetBrains Mono', monospace;
    font-size: 8rem;
    letter-spacing: -0.05em;

    @media (width >= 768px) {
      font-size: 12rem;
    }
  }

  .status-sub {
    position: absolute;
    top: 0;
    right: -2rem;
    font-size: 3rem;

    @media (width >= 768px) {
      right: -4rem;
      font-size: 4rem;
    }
  }

  .error-title {
    font-weight: 600;
    color: var(--art-gray-800, #383853);

    .dark & {
      color: var(--art-gray-200, #c7c7d1);
    }
  }

  .error-description {
    max-width: 400px;
    color: var(--art-gray-500, var(--art-gray-600));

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
    cursor: pointer;
    border-radius: var(--radius-sm);
    transition: all 150ms ease;

    &--primary {
      color: white;
      background-color: oklch(70% 0.23 260deg);

      &:hover {
        background-color: oklch(65% 0.2 260deg);
        transform: translateY(-1px);
      }
    }

    &--default {
      color: var(--art-gray-700, var(--art-gray-700));
      background-color: transparent;
      border: 1px solid var(--default-border, var(--default-border));

      .dark & {
        color: var(--art-gray-300, #ababba);
        border-color: rgb(255 255 255 / 10%);
      }

      &:hover {
        background-color: var(--art-hover-color, var(--art-gray-200));

        .dark & {
          background-color: var(--art-hover-color, #252530);
        }
      }
    }
  }
</style>
