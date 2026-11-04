<template>
  <div
    class="quant-empty-state"
    :role="type === 'error' ? 'alert' : type === 'loading' ? 'status' : undefined"
    :aria-live="type === 'loading' || type === 'error' ? 'polite' : undefined"
  >
    <div class="empty-illustration">
      <slot name="icon">
        <div class="default-icon" :class="iconClass">
          <i :class="icon" aria-hidden="true"></i>
        </div>
      </slot>
    </div>

    <div class="empty-content">
      <h3 class="empty-title">{{ title }}</h3>
      <p v-if="description" class="empty-description">{{ description }}</p>

      <div v-if="$slots.actions" class="empty-actions">
        <slot name="actions" />
      </div>

      <!-- 默认引导：空态不再是死胡同。服务端未绑定处理函数时兜底刷新页面。 -->
      <div v-else-if="showDefaultAction && primaryActionLabel" class="empty-actions">
        <el-button type="primary" @click="handlePrimaryAction">
          {{ primaryActionLabel }}
        </el-button>
        <el-button v-if="secondaryAction" @click="handleSecondaryAction">
          {{ secondaryAction }}
        </el-button>
      </div>
    </div>

    <div v-if="$slots.extra" class="empty-extra">
      <slot name="extra" />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, getCurrentInstance } from 'vue'

  type EmptyType = 'no-data' | 'loading' | 'error' | 'search' | 'history' | 'custom'

  const props = withDefaults(
    defineProps<{
      type?: EmptyType
      title?: string // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
      description?: string // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
      icon?: string // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
      primaryAction?: string // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
      secondaryAction?: string // eslint-disable-line vue/require-default-prop -- 可选 prop（undefined 由组件内部处理）
      /** 默认 true：所有空态都给出下一步引导，避免「暂无数据」成为死胡同 */
      showDefaultAction?: boolean
    }>(),
    {
      type: 'no-data',
      showDefaultAction: true
    }
  )

  const emit = defineEmits<{
    'primary-action': []
    'secondary-action': []
  }>()

  interface TypeConfig {
    icon: string
    title: string
    description: string
    primaryAction?: string
  }

  // 文案统一为「暂无…」句式，且描述里必须给出可执行的下一步。
  const typeConfig: Record<EmptyType, TypeConfig> = {
    'no-data': {
      icon: 'ri-inbox-2-line',
      title: '暂无数据',
      description: '当前没有可显示的内容，可刷新页面或调整筛选条件后重试。',
      primaryAction: '刷新'
    },
    loading: {
      icon: 'ri-loader-4-line',
      title: '加载中…',
      description: '正在获取数据，请稍候。'
    },
    error: {
      icon: 'ri-error-warning-line',
      title: '加载失败',
      description: '数据加载出现问题，可重试或检查网络后刷新。',
      primaryAction: '重试'
    },
    search: {
      icon: 'ri-search-line',
      title: '未找到结果',
      description: '暂无匹配的数据，可调整搜索条件后重试。',
      primaryAction: '刷新'
    },
    history: {
      icon: 'ri-history-line',
      title: '暂无历史记录',
      description: '完成第一次回测后，结果会显示在这里。'
    },
    custom: {
      icon: 'ri-file-3-line',
      title: '暂无内容',
      description: ''
    }
  }

  const config = computed(() => typeConfig[props.type])

  const icon = computed(() => props.icon || config.value.icon)
  const title = computed(() => props.title || config.value.title)
  const description = computed(() => props.description || config.value.description)
  const primaryActionLabel = computed(() => props.primaryAction ?? config.value.primaryAction ?? '')

  const iconClass = computed(() => {
    if (props.type === 'loading') return 'loading'
    if (props.type === 'error') return 'error'
    return 'default'
  })

  // 声明过的 emit 不会出现在 $attrs 中，需从 vnode.props 判断父组件是否绑定了处理函数。
  const instance = getCurrentInstance()

  function handlePrimaryAction() {
    const vnodeProps = (instance?.vnode.props ?? {}) as Record<string, unknown>
    const bound =
      typeof vnodeProps['onPrimaryAction'] === 'function' ||
      typeof vnodeProps['onPrimary-action'] === 'function'
    emit('primary-action')
    // 未绑定时给出真实行为，避免渲染一个点了没反应的「死按钮」
    if (!bound) window.location.reload()
  }

  const handleSecondaryAction = () => {
    emit('secondary-action')
  }
</script>

<style lang="scss" scoped>
  .quant-empty-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 48px 24px;
    text-align: center;
    animation: fadeIn 0.3s ease;
  }

  .empty-illustration {
    margin-bottom: 24px;

    .default-icon {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 80px;
      height: 80px;
      background: rgb(255 255 255 / 5%);
      border: 2px dashed rgb(255 255 255 / 15%);
      border-radius: 50%;

      i {
        font-size: 36px;
        color: var(--art-gray-500);
      }

      &.loading i {
        color: var(--theme-color, var(--art-primary));
        animation: spin 1.5s linear infinite;
      }

      &.error i {
        color: var(--art-danger, var(--art-error));
      }
    }
  }

  .empty-content {
    max-width: 400px;

    .empty-title {
      margin: 0 0 8px;
      font-size: 18px;
      font-weight: 600;
      color: var(--quant-text-main, var(--art-gray-900));
    }

    .empty-description {
      margin: 0;
      font-size: 14px;
      line-height: 1.6;
      color: var(--quant-text-faint, var(--art-gray-500));
    }
  }

  .empty-actions {
    display: flex;
    gap: 12px;
    justify-content: center;
    margin-top: 20px;
  }

  .empty-extra {
    width: 100%;
    padding-top: 24px;
    margin-top: 24px;
    border-top: 1px solid rgb(255 255 255 / 5%);
  }

  @keyframes fadeIn {
    from {
      opacity: 0;
      transform: translateY(10px);
    }

    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  @keyframes spin {
    from {
      transform: rotate(0deg);
    }

    to {
      transform: rotate(360deg);
    }
  }
</style>
