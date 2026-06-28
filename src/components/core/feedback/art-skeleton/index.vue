<!--
  ArtSkeleton - 骨架屏加载组件
  用于展示内容加载时的占位效果

  使用示例:
    <ArtSkeleton />
    <ArtSkeleton type="text" :rows="3" />
    <ArtSkeleton type="card" />
    <ArtSkeleton type="avatar" circle />
    <ArtSkeleton type="image" width="200px" height="150px" />
-->
<template>
  <div
    class="art-skeleton inline-block"
    :class="[wrapperClass]"
    :style="wrapperStyle"
    aria-hidden="true"
  >
    <!-- 文本骨架 -->
    <template v-if="type === 'text'">
      <div
        v-for="i in rows"
        :key="i"
        class="skeleton-item mb-2 last:mb-0"
        :class="[itemClass]"
        :style="getTextStyle(i)"
      />
    </template>

    <!-- 头像骨架 -->
    <template v-else-if="type === 'avatar'">
      <div
        class="skeleton-avatar"
        :class="{ 'rounded-full': circle, 'rounded-md': !circle }"
        :style="avatarStyle"
      />
    </template>

    <!-- 图片骨架 -->
    <template v-else-if="type === 'image'">
      <div class="skeleton-image rounded-md overflow-hidden" :style="imageStyle">
        <ArtSvgIcon icon="ri:image-line" class="text-3xl text-g-300" />
      </div>
    </template>

    <!-- 卡片骨架 -->
    <template v-else-if="type === 'card'">
      <div
        class="skeleton-card p-4 rounded-lg border border-[var(--default-border)] bg-[var(--default-box-color)]"
      >
        <!-- 卡片头部 -->
        <div class="flex items-center gap-3 mb-4">
          <div class="skeleton-avatar w-10 h-10 rounded-full" />
          <div class="flex-1">
            <div class="skeleton-item h-4 w-24 mb-2 rounded" />
            <div class="skeleton-item h-3 w-16 rounded" />
          </div>
        </div>
        <!-- 卡片内容 -->
        <div class="space-y-2">
          <div class="skeleton-item h-3 w-full rounded" />
          <div class="skeleton-item h-3 w-4/5 rounded" />
          <div class="skeleton-item h-3 w-3/5 rounded" />
        </div>
      </div>
    </template>

    <!-- 表格骨架 -->
    <template v-else-if="type === 'table'">
      <div class="skeleton-table">
        <!-- 表头 -->
        <div class="flex gap-4 p-3 border-b border-[var(--default-border)]">
          <div v-for="i in tableColumns" :key="i" class="skeleton-item h-4 flex-1 rounded" />
        </div>
        <!-- 表格行 -->
        <div
          v-for="row in tableRows"
          :key="row"
          class="flex gap-4 p-3 border-b border-[var(--default-border)]"
        >
          <div class="skeleton-item h-4 flex-1 rounded" />
          <div class="skeleton-item h-4 flex-1 rounded" />
          <div class="skeleton-item h-4 w-20 rounded" />
        </div>
      </div>
    </template>

    <!-- 文章骨架 -->
    <template v-else-if="type === 'article'">
      <div class="skeleton-article space-y-4">
        <div class="skeleton-item h-8 w-3/4 rounded" />
        <div class="skeleton-item h-4 w-full rounded" />
        <div class="skeleton-item h-4 w-full rounded" />
        <div class="skeleton-item h-4 w-2/3 rounded" />
        <div class="skeleton-item h-40 w-full rounded" />
        <div class="skeleton-item h-4 w-full rounded" />
        <div class="skeleton-item h-4 w-5/6 rounded" />
      </div>
    </template>

    <!-- 列表骨架 -->
    <template v-else-if="type === 'list'">
      <div class="skeleton-list space-y-3">
        <div v-for="i in rows" :key="i" class="flex items-center gap-3">
          <div class="skeleton-avatar w-10 h-10 rounded-full" />
          <div class="flex-1 space-y-2">
            <div class="skeleton-item h-4 w-1/2 rounded" />
            <div class="skeleton-item h-3 w-3/4 rounded" />
          </div>
          <div class="skeleton-item h-8 w-16 rounded" />
        </div>
      </div>
    </template>

    <!-- 自定义宽度骨架条 -->
    <template v-else>
      <div class="skeleton-item" :class="itemClass" :style="customStyle" />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'

  defineOptions({ name: 'ArtSkeleton' })

  interface Props {
    /** 骨架屏类型 */
    type?: 'text' | 'avatar' | 'image' | 'card' | 'table' | 'article' | 'list' | 'custom'
    /** 行数（用于 text、list 类型） */
    rows?: number
    /** 宽度 */
    width?: string | number
    /** 高度 */
    height?: string | number
    /** 是否圆形（用于 avatar 类型） */
    circle?: boolean
    /** 动画方向: left-to-right | right-to-left */
    animate?: 'left-to-right' | 'right-to-left'
    /** 表格列数（用于 table 类型） */
    tableColumns?: number
    /** 表格行数（用于 table 类型） */
    tableRows?: number
  }

  const props = withDefaults(defineProps<Props>(), {
    type: 'text',
    rows: 3,
    width: undefined,
    height: undefined,
    circle: false,
    animate: 'left-to-right',
    tableColumns: 4,
    tableRows: 5
  })

  // 基础宽度
  const baseWidth = computed(() => {
    if (props.width) {
      return typeof props.width === 'number' ? `${props.width}px` : props.width
    }
    return '100%'
  })

  // 基础高度
  const baseHeight = computed(() => {
    if (props.height) {
      return typeof props.height === 'number' ? `${props.height}px` : props.height
    }
    return undefined
  })

  // 容器样式
  const wrapperStyle = computed(() => {
    return {
      width: props.type === 'custom' ? baseWidth.value : 'auto'
    }
  })

  // 骨架条样式
  const itemClass = computed(() => {
    return 'bg-g-200 dark:bg-g-700 animate-pulse'
  })

  // 获取骨架条样式
  const getTextStyle = (index: number) => {
    const widths = ['100%', '85%', '95%', '80%', '70%']
    return {
      width: widths[(index - 1) % widths.length],
      height: baseHeight.value || '12px'
    }
  }

  // 头像样式
  const avatarStyle = computed(() => {
    return {
      width: baseWidth.value || '40px',
      height: baseHeight.value || '40px'
    }
  })

  // 图片样式
  const imageStyle = computed(() => {
    return {
      width: baseWidth.value || '200px',
      height: baseHeight.value || '150px'
    }
  })

  // 自定义样式
  const customStyle = computed(() => {
    const style: Record<string, string> = {}
    if (baseWidth.value) style.width = baseWidth.value
    if (baseHeight.value) style.height = baseHeight.value
    return style
  })

  // 容器类
  const wrapperClass = computed(() => {
    return {
      'animate-shimmer': props.animate === 'left-to-right',
      'animate-shimmer-rtl': props.animate === 'right-to-left'
    }
  })
</script>

<style lang="scss" scoped>
  .animate-shimmer {
    background: linear-gradient(
      90deg,
      oklch(0% 0 0deg / 6%) 0%,
      oklch(0% 0 0deg / 10%) 50%,
      oklch(0% 0 0deg / 6%) 100%
    );
    background-size: 200% 100%;
    animation: shimmer 1.5s infinite;
  }

  .animate-shimmer-rtl {
    background: linear-gradient(
      -90deg,
      oklch(0% 0 0deg / 6%) 0%,
      oklch(0% 0 0deg / 10%) 50%,
      oklch(0% 0 0deg / 6%) 100%
    );
    background-size: 200% 100%;
    animation: shimmer-rtl 1.5s infinite;
  }

  .dark {
    .animate-shimmer,
    .animate-shimmer-rtl {
      background: linear-gradient(
        90deg,
        oklch(0% 0 0deg / 10%) 0%,
        oklch(0% 0 0deg / 15%) 50%,
        oklch(0% 0 0deg / 10%) 100%
      );
      background-size: 200% 100%;
    }
  }

  @keyframes shimmer {
    0% {
      background-position: 200% 0;
    }

    100% {
      background-position: -200% 0;
    }
  }

  @keyframes shimmer-rtl {
    0% {
      background-position: -200% 0;
    }

    100% {
      background-position: 200% 0;
    }
  }

  .skeleton-item {
    position: relative;
    overflow: hidden;

    &::after {
      position: absolute;
      inset: 0;
      content: '';
      background: linear-gradient(
        90deg,
        transparent 0%,
        oklch(0% 0 0deg / 4%) 50%,
        transparent 100%
      );
      animation: highlight 2s infinite;
    }
  }

  @keyframes highlight {
    0% {
      transform: translateX(-100%);
    }

    100% {
      transform: translateX(100%);
    }
  }
</style>
