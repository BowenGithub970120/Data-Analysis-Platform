/** * ResponsiveDialog — 响应式对话框包装器 * * 自动适配移动端全屏/桌面端居中，统一处理: * - 移动端:
width = calc(100vw - 32px), 最大高度适配 * - 桌面端: 保持原始 width * - 关闭按钮位置适配安全区域 * *
@example *
<ResponsiveDialog v-model="visible" title="设置" width="600px" :fullscreen-mobile="true">
 *   <settings-form />
 * </ResponsiveDialog>
*/

<template>
  <ElDialog
    v-model="dialogVisible"
    :title="title"
    :width="computedWidth"
    :fullscreen="isFullscreen"
    :close-on-click-modal="closeOnClickModal"
    :close-on-press-escape="closeOnPressEscape"
    :show-close="showClose"
    :append-to-body="appendToBody"
    :destroy-on-close="destroyOnClose"
    :class="['resp-dialog', { 'is-mobile-full': isMobile }]"
  >
    <slot />
    <template v-if="$slots.footer" #footer>
      <slot name="footer" />
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useResponsive } from '@/composables/useResponsive'

  const props = withDefaults(
    defineProps<{
      modelValue: boolean
      title?: string
      width?: string
      /** 移动端是否全屏展示（默认 true） */
      fullscreenMobile?: boolean
      closeOnClickModal?: boolean
      closeOnPressEscape?: boolean
      showClose?: boolean
      appendToBody?: boolean
      destroyOnClose?: boolean
    }>(),
    {
      title: '',
      width: '600px',
      fullscreenMobile: true,
      closeOnClickModal: false,
      closeOnPressEscape: true,
      showClose: true,
      appendToBody: true,
      destroyOnClose: false
    }
  )

  const emit = defineEmits<{
    'update:modelValue': [value: boolean]
  }>()

  const { isMobile } = useResponsive()

  const dialogVisible = computed({
    get: () => props.modelValue,
    set: (val) => emit('update:modelValue', val)
  })

  const computedWidth = computed(() => {
    if (isMobile.value) return 'calc(100vw - 32px)'
    return props.width
  })

  const isFullscreen = computed(() => {
    return isMobile.value && props.fullscreenMobile
  })
</script>
