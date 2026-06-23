<!-- 图标组件 -->
<template>
  <Icon
    v-if="icon"
    :icon="icon"
    :width="size"
    :height="size"
    :style="mergedStyle"
    :class="mergedClass"
    mode="svg"
  />
</template>

<script setup lang="ts">
  import { Icon, loadIcon } from '@iconify/vue'
  import { computed, watch, onMounted } from 'vue'

  defineOptions({ name: 'ArtSvgIcon', inheritAttrs: false })

  interface Props {
    /** Iconify icon name (e.g. "ri:add-line") */
    icon?: string
    /** 图标尺寸（数字=px，或带单位字符串如 "1em"），默认 16 */
    size?: number | string
  }

  const props = withDefaults(defineProps<Props>(), {
    icon: '',
    size: 16
  })

  const attrs = useAttrs()

  // 合并 class
  const mergedClass = computed(() => {
    const base = 'art-svg-icon inline-flex items-center justify-center'
    const extra = ((attrs.class as string) || '').trim()
    return extra ? `${base} ${extra}` : base
  })

  // 合并 style（width/height 由 size prop 通过 :width/:height 控制）
  const mergedStyle = computed(() => {
    const s = (attrs.style as string) || ''
    return s
  })

  // 预加载图标（解决 @iconify/vue v5 图标初始为空的问题）
  const preloadIcon = async (iconName: string) => {
    try {
      await loadIcon(iconName)
    } catch (error: unknown) {
      console.error('[ArtSvgIcon->preloadIcon] error:', error)
    }
  }

  onMounted(() => {
    if (props.icon) {
      preloadIcon(props.icon)
    }
  })

  watch(
    () => props.icon,
    (newIcon) => {
      if (newIcon) {
        preloadIcon(newIcon)
      }
    }
  )
</script>

<style scoped>
  /* 防御性样式：防止父级 font-size 或全局 svg 规则影响图标实际渲染尺寸 */
  .art-svg-icon {
    flex-shrink: 0;
    width: 1em;
    height: 1em;
  }
</style>
