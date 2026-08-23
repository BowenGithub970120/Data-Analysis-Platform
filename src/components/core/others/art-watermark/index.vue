<!-- 水印组件 -->
<template>
  <div
    v-if="effectiveVisible"
    class="fixed left-0 top-0 h-screen w-screen pointer-events-none"
    :style="{ zIndex: zIndex }"
  >
    <ElWatermark
      :content="effectiveContent"
      :font="{ fontSize: effectiveFontSize, color: fontColor }"
      :rotate="rotate"
      :gap="[effectiveGapX, effectiveGapY]"
      :offset="[offsetX, offsetY]"
    >
      <div style="height: 100vh"></div>
    </ElWatermark>
  </div>
</template>

<script setup lang="ts">
  import AppConfig from '@/config'
  import { useSettingStore } from '@/store/modules/setting'
  import { useUserStore } from '@/store/modules/user'

  defineOptions({ name: 'ArtWatermark' })

  const settingStore = useSettingStore()
  const { watermarkVisible, isDark } = storeToRefs(settingStore)

  const userStore = useUserStore()
  const userInfo = computed(() => userStore.info)

  /** 是否为 R_USER 角色 */
  const isRUser = computed(() => {
    const roles = userInfo.value?.roles
    return Array.isArray(roles) && roles.includes('R_USER')
  })

  /** R_USER 时强制显示水印，否则跟随用户设置 */
  const effectiveVisible = computed(
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    () => isRUser.value || ((watermarkVisible as any)?.value ?? false)
  )

  /** R_USER 时强制水印内容 */
  const effectiveContent = computed(() =>
    isRUser.value ? '仅供个人学习使用，严禁商业目的' : props.content
  )

  /** R_USER 时增大字体 */
  const effectiveFontSize = computed(() => (isRUser.value ? 20 : props.fontSize))

  /** R_USER 时增大间距 */
  const effectiveGapX = computed(() => (isRUser.value ? 150 : props.gapX))
  const effectiveGapY = computed(() => (isRUser.value ? 150 : props.gapY))

  interface WatermarkProps {
    /** 水印内容 */
    content?: string
    /** 水印是否可见 */
    visible?: boolean
    /** 水印字体大小 */
    fontSize?: number
    /** 水印字体颜色（支持传入，不传则根据主题自动适配） */
    fontColor?: string
    /** 水印旋转角度 */
    rotate?: number
    /** 水印间距X */
    gapX?: number
    /** 水印间距Y */
    gapY?: number
    /** 水印偏移X */
    offsetX?: number
    /** 水印偏移Y */
    offsetY?: number
    /** 水印层级 */
    zIndex?: number
  }

  const props = withDefaults(defineProps<WatermarkProps>(), {
    content: AppConfig.systemInfo.name,
    visible: false,
    fontSize: 16,
    rotate: -22,
    gapX: 100,
    gapY: 100,
    offsetX: 50,
    offsetY: 50,
    zIndex: 3100,
    fontColor: ''
  })

  // 暗色模式下自动使用更亮的颜色确保水印可见
  const fontColor = computed(() => {
    if (props.fontColor) return props.fontColor
    return isDark?.value ? 'rgba(200, 200, 200, 0.12)' : 'rgba(128, 128, 128, 0.2)'
  })
</script>
